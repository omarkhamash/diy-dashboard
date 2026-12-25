"""Draws the guide pictures from the parts list, like the drawings in a furniture manual.

x goes right, y goes towards the viewer and z goes up. All sizes are in mm.
"""
from collections import namedtuple

Box = namedtuple("Box", "id name x y z w d h round")

WOOD = ("#f1e6d0", "#e0cfae", "#cfbb95")  # top, left side, right side
NEW = ("#8fd0ac", "#5fae83", "#468f68")
LINE = "#3a3328"
MAX_PARTS = 60


def boxes(parts):
    """The parts that can be drawn."""
    found = [
        Box(p["id"], p["name"], p["x"], p["y"], p["z"], p["width"], p["depth"], p["height"], p["round"])
        for p in parts[:MAX_PARTS]
    ]
    return [box for box in found if min(box.w, box.d, box.h) > 0]


def flat(x, y, z):
    """Turns a point in space into a point on the paper."""
    return (x - y) * 0.866, (x + y) * 0.5 - z


def corners(box):
    return [
        flat(x, y, z)
        for x in (box.x, box.x + box.w) for y in (box.y, box.y + box.d) for z in (box.z, box.z + box.h)
    ]


def covers(a, b):
    """True when a must be drawn after b, because it stands in front of it or on top."""
    ax, ay = zip(*corners(a))
    bx, by = zip(*corners(b))
    if min(ax) >= max(bx) or min(bx) >= max(ax) or min(ay) >= max(by) or min(by) >= max(ay):
        return False  # They do not touch on the paper.
    # How far a is in front of b in each direction. The clearest direction decides.
    front = max(a.x - b.x - b.w, a.y - b.y - b.d, a.z - b.z - b.h)
    behind = max(b.x - a.x - a.w, b.y - a.y - a.d, b.z - a.z - a.h)
    return front > behind


def back_to_front(items):
    """Sorts the parts so the nearest one is drawn last."""
    waiting = sorted(items, key=lambda b: b.x + b.y + b.z)
    behind = {a: {b for b in waiting if b != a and covers(a, b)} for a in waiting}
    done = []
    while waiting:
        free = next((a for a in waiting if not behind[a] & set(waiting)), waiting[0])
        waiting.remove(free)
        done.append(free)
    return done


def kinds(items):
    """Groups equal parts: {(name, sizes): [parts]}."""
    groups = {}
    for box in items:
        sizes = tuple(sorted((box.w, box.d, box.h)))
        groups.setdefault((box.name, sizes), []).append(box)
    return groups


def laid_out(items):
    """One of each kind, lying side by side, for steps before the parts are joined."""
    result, y = [], 0
    for (name, (thin, middle, long)), group in kinds(items).items():
        if group[0].round:
            result.append(group[0]._replace(x=0, y=y, z=0))
            y += group[0].d
        else:
            result.append(group[0]._replace(x=0, y=y, z=0, w=long, d=middle, h=thin))
            y += middle
        y += max(60, long // 12)
    return result


def draw(items, new=()):
    """Returns the drawing as SVG text. Parts whose id is in new are green and get a letter."""
    points = [point for box in items for point in corners(box)]
    left, top = min(x for x, _ in points), min(y for _, y in points)
    wide, high = max(x for x, _ in points) - left, max(y for _, y in points) - top
    scale = min(560 / wide, 300 / high)
    move_x, move_y = (640 - wide * scale) / 2, 30

    def at(x, y, z):
        px, py = flat(x, y, z)
        return (px - left) * scale + move_x, (py - top) * scale + move_y

    def shape(places, color, extra=""):
        text = " ".join(f"{x:.1f},{y:.1f}" for x, y in (at(*place) for place in places))
        return f'<polygon points="{text}" fill="{color}" {extra}/>'

    svg = []
    ordered = back_to_front(items)
    for box in ordered:
        light, side, dark = NEW if box.id in new else WOOD
        x, y, z, x2, y2, z2 = box.x, box.y, box.z, box.x + box.w, box.y + box.d, box.z + box.h
        if box.round:
            cx, cy = at(x + box.w / 2, y + box.d / 2, z2)
            _, low = at(x + box.w / 2, y + box.d / 2, z)
            r = min(box.w, box.d) / 2 * scale
            rx, ry = r * 1.225, r * 0.707
            svg.append(
                f'<path d="M{cx - rx:.1f},{cy:.1f} V{low:.1f} A{rx:.1f},{ry:.1f} 0 0 0 {cx + rx:.1f},{low:.1f} V{cy:.1f}"'
                f' fill="{side}"/><ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{rx:.1f}" ry="{ry:.1f}" fill="{light}"/>'
            )
            continue
        svg.append(shape([(x, y2, z), (x2, y2, z), (x2, y2, z2), (x, y2, z2)], side))
        svg.append(shape([(x2, y, z), (x2, y2, z), (x2, y2, z2), (x2, y, z2)], dark))
        svg.append(shape([(x, y, z2), (x2, y, z2), (x2, y2, z2), (x, y2, z2)], light))

    # New parts get a dashed outline on top when an older part stands in front of them.
    older = [box for box in items if box.id not in new]
    for box in ordered:
        if box.id in new and not box.round and any(covers(other, box) for other in older):
            x, y, z, x2, y2, z2 = box.x, box.y, box.z, box.x + box.w, box.y + box.d, box.z + box.h
            outline = [(x, y, z2), (x2, y, z2), (x2, y, z), (x2, y2, z), (x, y2, z), (x, y2, z2)]
            svg.append(shape(outline, "none", 'stroke="#1f6b4a" stroke-width="1.6" stroke-dasharray="5 4"'))

    marked = [box for box in items if box.id in new]
    placed = []
    for number, group in enumerate(kinds(marked).values()):
        nearest = sorted(group, key=lambda b: -(b.x + b.y + b.z))
        spots = [
            at(b.x + b.w * part, b.y + b.d * part, b.z + (b.h if b.h <= b.w else b.h / 2))
            for part in (0.5, 0.3, 0.7) for b in nearest
        ]
        # The first spot where the letter does not cover another letter.
        free = [(x, y) for x, y in spots if all((x - px) ** 2 + (y - py) ** 2 > 28 ** 2 for px, py in placed)]
        cx, cy = (free or spots)[0]
        placed.append((cx, cy))
        svg.append(
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="13" fill="#fff"/>'
            f'<text x="{cx:.1f}" y="{cy + 5:.1f}" font-family="sans-serif" font-size="15" font-weight="bold"'
            f' text-anchor="middle" fill="{LINE}" stroke="none">{letter(number)}</text>'
        )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 {high * scale + 60:.0f}" width="640"'
        f' height="{high * scale + 60:.0f}"><rect width="100%" height="100%" rx="10" fill="#fffdf8"/>'
        f'<g stroke="{LINE}" stroke-width="1.2" stroke-linejoin="round">{"".join(svg)}</g></svg>'
    )


def letter(number):
    return chr(ord("A") + number) if number < 26 else str(number + 1)


def labels(items, with_sizes=True):
    """What the letters mean, for example 'A: 4 × Leg, 45 × 45 × 712 mm'."""
    return [
        f"{letter(number)}: {len(group)} × {name}"
        + (f", {' × '.join(str(size) for size in sizes)} mm" if with_sizes else "")
        for number, ((name, sizes), group) in enumerate(kinds(items).items())
    ]


def finished(project):
    """A drawing of the finished project, or None if there are no parts."""
    items = boxes(project.get("parts", []))
    return draw(items) if items else None


def guide_pictures(project):
    """One (drawing, labels) for each guide step, or None for a step without a picture.

    The action is join (put in place), work (work on the parts) or show (show how they will sit).
    """
    with_sizes = not project.get("example_sizes")
    items = boxes(project.get("parts", []))
    joined, result = set(), []
    for step in project.get("pictures", [])[: len(project["guide"])]:
        used = [box for box in items if box.id in step["parts"]]
        ids = {box.id for box in used}
        if step["action"] == "join":
            joined |= ids
        if not used:
            result.append(None)
        elif step["action"] == "show":
            result.append((draw(used, ids), labels(used, with_sizes)))
        elif ids <= joined:
            result.append((draw([box for box in items if box.id in joined], ids), labels(used, with_sizes)))
        else:
            result.append((draw(laid_out(used), ids), labels(used, with_sizes)))
    return result + [None] * (len(project["guide"]) - len(result))
