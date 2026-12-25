"""The AI project maker: turns "I want to make a table" into a whole project."""
from typing import Literal

import anthropic
import httpx2
from pydantic import BaseModel, ValidationError

MODEL = "claude-opus-5-6"
MAX_TOKENS = 64000  # Room for the thinking and a big project. Only what is used costs money.

INSTRUCTIONS = """You plan DIY projects for a hobby builder in Denmark who has basic tools.
You get a wish, or an existing project and a change to make to it. Return the full project.

- Write in the language the builder uses.
- When size, material or style is not given, choose something sensible and say what you chose in the description. The builder can ask for changes afterwards.
- Decide on the measurements first. The items, cut list and guide must agree with each other, and the bought material must be enough for every cut.
- items: everything to buy, including screws, glue, sandpaper and finish. The quantity is the number of units to buy and the price is for one unit.
- Prices are your best estimate in DKK including VAT. Pick the store where the item is normally sold.
- tools: what the builder needs to have. Tools are not part of the items.
- cut_list: one line per kind of part, with count and measurements in mm. Leave it empty if nothing is cut.
- guide: 6 to 12 steps in order. Each step says exactly what to do, with measurements, screw sizes and drying times where they matter.
- parts: every piece of the finished project as a box, used to draw the guide pictures. Whole mm. x goes right, y goes towards the viewer, z goes up from the floor at 0, and x, y, z is the corner with the lowest numbers. width is along x, depth along y and height along z. Boxes touch but never overlap. Sizes match the cut list. Give each piece a short unique id, and give equal pieces the same name. Set round to true only for an upright cylinder. Use at most 40 parts and leave out screws and other small things. For a repair or decoration, draw the main things involved as simple boxes.
- pictures: exactly one for each guide step, in the same order. parts holds the ids of the pieces that step works on. Use the action join when pieces are put in their final place, so the drawing grows step by step, and work for everything else, such as measuring, cutting, drilling, sanding and painting. Every piece is joined in exactly one step.
- safety: 3 to 6 checks that fit this project, not general advice.
- warning: the one serious risk to know before starting, such as load, children's use or work that needs an authorised professional. Leave it empty if there is none.
- If the wish is not something to build, repair or decorate, or is not safe to do yourself, set possible to false, explain why in message in one or two sentences, and leave the other fields empty."""


class Item(BaseModel):
    name: str
    unit: str
    quantity: int
    price: float
    store: Literal["Bauhaus", "Silvan", "Harald Nyborg", "Jem & Fix", "IKEA", "Other"]
    note: str


class Part(BaseModel):
    id: str
    name: str
    x: int
    y: int
    z: int
    width: int
    depth: int
    height: int
    round: bool


class Picture(BaseModel):
    action: Literal["join", "work"]
    parts: list[str]


class Project(BaseModel):
    possible: bool
    message: str
    name: str
    description: str
    warning: str
    difficulty: Literal["Easy", "Medium", "Hard"]
    hours: float
    tools: list[str]
    items: list[Item]
    cut_list: list[str]
    guide: list[str]
    parts: list[Part]
    pictures: list[Picture]
    safety: list[str]


class AIError(Exception):
    """Something went wrong. The text can be shown to the visitor."""


def ask(client, question):
    """Sends the question. Returns the project, or None if the answer does not have the right format."""
    # The answer is streamed, because a big project takes minutes to write.
    with client.beta.messages.stream(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=INSTRUCTIONS,
        messages=[{"role": "user", "content": question}],
        output_config={
            "effort": "medium",
            "format": {"type": "json_schema", "schema": anthropic.transform_schema(Project)},
        },
        # If the model declines by mistake, another Claude model tries.
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    ) as stream:
        answer = stream.get_final_message()

    # Shown in the app's log. It tells why an answer failed, and never what the builder wrote.
    print(f"HandyAId: stopped with {answer.stop_reason} after {answer.usage.output_tokens} tokens")
    if answer.stop_reason == "max_tokens":
        raise AIError("That project is too big for one plan. Split it up, and ask for one part at a time.")
    if answer.stop_reason == "refusal":
        raise AIError("HandyAId will not help with that. Try to describe it differently.")
    texts = [block.text for block in answer.content if block.type == "text"]
    if answer.stop_reason != "end_turn" or not texts:
        return None
    try:
        return Project.model_validate_json(texts[-1])
    except ValidationError:
        return None


def make_project(api_key, wish, current=None):
    """Asks Claude for a project. Give the current project to change it instead."""
    if current is None:
        question = f"I want to make this: {wish}"
    else:
        question = f"My project:\n{current.model_dump_json()}\n\nChange this: {wish}"

    client = anthropic.Anthropic(api_key=api_key, timeout=300, max_retries=1)
    try:
        project = ask(client, question) or ask(client, question)  # One more try if the format is wrong.
    except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as error:
        raise AIError("The API key does not work. Check it in the app's secrets.") from error
    except anthropic.RateLimitError as error:
        raise AIError("HandyAId is busy. Wait a minute and try again.") from error
    except anthropic.APIStatusError as error:
        if "credit balance" in str(error):
            raise AIError("The Claude account has no credits left.") from error
        raise AIError("HandyAId could not answer right now. Try again in a moment.") from error
    except (anthropic.APIConnectionError, httpx2.HTTPError) as error:
        raise AIError("Could not reach HandyAId, or it took too long. Try again.") from error

    if project is None:
        raise AIError("HandyAId's answer could not be read. Try again.")
    if not project.possible:
        raise AIError(project.message or "HandyAId could not make a project out of that.")
    if not (project.name.strip() and project.items and project.guide and project.safety):
        raise AIError("HandyAId gave an incomplete answer. Try again.")
    return project
