"""Draw the study index as a stippled version of the Atlas mark."""

from functools import lru_cache
from math import atan2, cos, hypot, pi, sin, sqrt, tau
from urllib.parse import urlencode

from database import clean_display

# Cubic curves in a 500-unit square. Leave tapered channels between dots.
# Each line is a width at the base and the tip, then four control points.
BRANCHES = (
    (24, 17, 198, 503, 255, 449, 297, 389, 261, 301),
    (18, 10, 261, 301, 229, 240, 208, 199, 250, 134),
    (11, 2, 250, 134, 284, 89, 262, 77, 305, 29),
    (8, 1, 242, 147, 252, 109, 214, 94, 230, 46),
    (6, 1, 268, 106, 293, 86, 313, 92, 333, 56),
    (7, 1, 224, 204, 239, 181, 293, 185, 308, 120),
    (14, 6, 259, 287, 248, 229, 336, 220, 355, 154),
    (7, 1, 355, 154, 367, 112, 336, 102, 363, 72),
    (6, 1, 352, 161, 366, 137, 396, 143, 405, 104),
    (9, 1, 310, 216, 365, 197, 391, 239, 448, 155),
    (5, 1, 384, 211, 400, 213, 436, 235, 460, 210),
    (6, 1, 280, 240, 298, 209, 270, 212, 284, 181),
    (9, 1, 266, 309, 279, 274, 369, 296, 400, 243),
    (5, 1, 329, 281, 356, 273, 387, 304, 434, 262),
    (14, 5, 273, 350, 320, 312, 395, 360, 439, 294),
    (6, 1, 435, 300, 451, 279, 447, 254, 477, 237),
    (7, 1, 342, 333, 366, 340, 393, 392, 448, 348),
    (5, 1, 378, 358, 396, 371, 382, 396, 399, 404),
    (10, 1, 270, 391, 325, 358, 339, 409, 397, 405),
    (6, 1, 307, 382, 330, 390, 302, 417, 337, 450),
    (13, 5, 261, 305, 212, 259, 143, 295, 115, 216),
    (7, 1, 116, 220, 107, 192, 115, 156, 84, 119),
    (6, 1, 127, 240, 105, 215, 69, 239, 45, 185),
    (5, 1, 93, 223, 63, 219, 69, 248, 28, 241),
    (5, 1, 113, 205, 101, 182, 81, 201, 59, 155),
    (9, 2, 235, 250, 201, 207, 163, 215, 179, 117),
    (6, 1, 177, 137, 189, 89, 165, 89, 189, 45),
    (5, 1, 187, 188, 162, 161, 136, 157, 134, 95),
    (6, 1, 216, 281, 170, 276, 187, 234, 150, 201),
    (13, 4, 274, 338, 220, 296, 188, 357, 109, 347),
    (6, 1, 112, 347, 86, 343, 79, 323, 43, 339),
    (8, 1, 201, 333, 139, 339, 159, 289, 64, 288),
    (4, 1, 121, 301, 104, 291, 89, 321, 36, 296),
    (7, 1, 189, 338, 151, 360, 175, 392, 94, 396),
    (4, 1, 152, 373, 142, 381, 146, 405, 124, 422),
    (9, 1, 269, 383, 230, 394, 207, 366, 169, 446),
    (5, 1, 219, 390, 193, 401, 228, 426, 202, 450),
)


def _channels():
    """Index the empty space for quick distance checks on a small grid."""
    grid = {}
    for base, tip, x0, y0, x1, y1, x2, y2, x3, y3 in BRANCHES:
        for step in range(81):
            t = step / 80
            u = 1 - t
            x = u**3 * x0 + 3 * u * u * t * x1 + 3 * u * t * t * x2 + t**3 * x3
            y = u**3 * y0 + 3 * u * u * t * y1 + 3 * u * t * t * y2 + t**3 * y3
            radius = (base * u + tip * t) / 2 + 2.2
            for i in range(int((x - radius) // 16), int((x + radius) // 16) + 1):
                for j in range(int((y - radius) // 16), int((y + radius) // 16) + 1):
                    grid.setdefault((i, j), []).append((x, y, radius**2))
    return grid


@lru_cache(maxsize=4)
def _positions(count):
    """A golden-angle spiral leaves even spacing without imposing a grid."""
    grid = _channels()
    points = []
    pitch = 194 / sqrt(max(count, 1))
    i = 0
    while len(points) < count:
        a = i * pi * (3 - sqrt(5))
        radius = sqrt(i + 0.5) * pitch
        i += 1
        x = 250 + radius * cos(a)
        y = 250 + radius * sin(a)
        near = grid.get((x // 16, y // 16), ())
        if any((x - u) ** 2 + (y - v) ** 2 < r2 for u, v, r2 in near):
            continue
        points.append((x, y))

    # Sort around a slightly curved midline to keep each group contiguous.
    def sector(point):
        x, y = point
        return (atan2(y - 270, x - 248 - 24 * sin((y - 270) / 54)) - pi / 2) % tau

    scale = 239 / max((hypot(x - 250, y - 250) for x, y in points), default=239)
    return [
        (round(250 + (x - 250) * scale, 1), round(250 + (y - 250) * scale, 1))
        for x, y in sorted(points, key=sector)
    ], round(min(6, pitch * scale * 0.68), 2)


def study_figure(rows):
    """Return one mark per GEO series and equivalent links into the index."""
    species = ("Homo sapiens", "Mus musculus")
    groups = [
        dict(key="human", name="Human", description="human studies", species=species[0]),
        dict(key="mouse", name="Mouse", description="mouse studies", species=species[1]),
        dict(key="other", name="Other species", description="studies of other species", species=""),
        dict(
            key="mixed",
            name="Multiple species",
            description="studies of multiple species",
            species="",
        ),
        dict(
            key="unknown",
            name="Unrecorded",
            description="studies of unspecified organisms",
            species="",
        ),
    ]
    for group in groups:
        group.update(dots=[], organisms=set(), linked=0)
    coords, radius = _positions(len(rows))
    points = iter(coords)
    dimmed = set()
    for row in rows:
        organism = clean_display(row["organism"], "")
        index = {species[0]: 0, species[1]: 1, "Multiple species": 3, "": 4}.get(organism, 2)
        group = groups[index]
        group["organisms"].add(organism or "Unrecorded")
        if not row.get("matches", True):
            dimmed.add(row["object_id"])
        linked = bool(row["evidence_count"])
        group["linked"] += int(linked)
        group["dots"].append((row["object_id"], linked))

    groups = [group for group in groups if group["dots"]]
    for group in groups:
        group["query"] = urlencode([("organism", item) for item in sorted(group["organisms"])])
        group["dots"] = [(*next(points), key, linked) for key, linked in group["dots"]]
    return dict(groups=groups, radius=radius, dimmed=dimmed, total=len(rows))
