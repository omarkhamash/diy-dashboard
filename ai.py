"""The AI project maker: turns "I want to make a table" into a whole project."""
from typing import Literal

import anthropic
from pydantic import BaseModel, ValidationError

MODEL = "claude-opus-5-6"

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
    safety: list[str]


class AIError(Exception):
    """Something went wrong. The text can be shown to the visitor."""


def make_project(api_key, wish, current=None):
    """Asks Claude for a project. Give the current project to change it instead."""
    if current is None:
        question = f"I want to make this: {wish}"
    else:
        question = f"My project:\n{current.model_dump_json()}\n\nChange this: {wish}"

    client = anthropic.Anthropic(api_key=api_key, timeout=180, max_retries=1)
    try:
        answer = client.beta.messages.parse(
            model=MODEL,
            max_tokens=16000,
            system=INSTRUCTIONS,
            messages=[{"role": "user", "content": question}],
            output_config={"effort": "medium"},
            output_format=Project,
            # If the model declines by mistake, another Claude model tries.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
    except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as error:
        raise AIError("The API key does not work. Check it in the app's secrets.") from error
    except anthropic.RateLimitError as error:
        raise AIError("The AI is busy. Wait a minute and try again.") from error
    except anthropic.APIStatusError as error:
        if "credit balance" in str(error):
            raise AIError("The Claude account has no credits left.") from error
        raise AIError("The AI could not answer right now. Try again in a moment.") from error
    except anthropic.APIConnectionError as error:
        raise AIError("Could not reach the AI, or it took too long. Try again.") from error
    except (ValidationError, ValueError) as error:
        raise AIError("The AI gave an incomplete answer. Try again.") from error

    project = answer.parsed_output
    if answer.stop_reason != "end_turn" or project is None:
        raise AIError("The AI did not finish the project. Try again or describe it differently.")
    if not project.possible:
        raise AIError(project.message or "The AI could not make a project out of that.")
    if not (project.name.strip() and project.items and project.guide and project.safety):
        raise AIError("The AI gave an incomplete answer. Try again.")
    return project
