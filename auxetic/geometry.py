"""A sheet consists of alternating rows of inward-pointing chevrons."""

from dataclasses import dataclass
from math import cos, isfinite, radians, sin

from shapely import LineString, Point, Polygon, box, union_all

FAMILIES = ("reentrant", "squares", "antitetrachiral")


@dataclass(frozen=True)
class Cell:
    angle: float = 25
    length: float = 5
    height: float = 8
    width: float = 1
    columns: int = 3
    rows: int = 3
    family: str = "reentrant"

    @property
    def run(self):
        return self.length * cos(radians(self.angle))

    @property
    def rise(self):
        return self.length * sin(radians(self.angle))

    @property
    def pitch(self):
        if self.family != "reentrant":
            step = 2 * self.run + 1.2 if self.family == "squares" else self.height
            return step, step
        return 2 * self.run, 2 * (self.height - self.rise)

    def validate(self, minimum, *, as_built=False):
        sizes = (self.length, self.height, self.width, minimum)
        if not all(isfinite(x) and x > 0 for x in sizes):
            raise ValueError("Dimensions must be positive and finite")
        if not 0 < self.angle < 90 or self.width < minimum:
            raise ValueError("Invalid angle or undersized ligament")
        if any(type(n) is not int or n < 1 for n in (self.columns, self.rows)):
            raise ValueError("Repeat counts must be positive integers")
        if self.family not in FAMILIES:
            raise ValueError("Unknown lattice family")
        if self.family != "reentrant":
            if (
                not 3 <= self.angle <= 32
                or self.width > (1.8 if as_built else 1.6)
                or self.length != 5
                or self.height != 8
            ):
                raise ValueError("Unsupported geometry for rotating units")
            return
        if self.run <= self.width or self.height - 2 * self.rise <= self.width / cos(
            radians(self.angle)
        ):
            raise ValueError("Insufficient clearance between ribs")


def ribs(cell):
    """Each consecutive pair of zigzags shares alternating vertical posts."""
    previous = None
    for j in range(2 * cell.rows):
        y = (j // 2) * cell.pitch[1]
        row = []
        for i in range(2 * cell.columns + 1):
            offset = (i % 2) * cell.rise
            row.append((i * cell.run, y + (cell.height - offset if j % 2 else offset)))
        yield LineString(row)
        if previous is not None:
            for i in range((j + 1) % 2, len(row), 2):
                yield LineString([previous[i], row[i]])
        previous = row


def rotating_units(cell):
    """Checkerboard units with opposite rotations and flat external grip tabs."""
    square = cell.family == "squares"
    step = cell.pitch[0]
    a = cell.run if square else 2.6
    offset = cell.rise if square else a * sin(radians(cell.angle))
    half = cell.width / 2
    for j in range(cell.rows):
        for i in range(cell.columns):
            x, y = i * step, j * step
            b = offset * (-1) ** (i + j)
            if square:
                yield Polygon(
                    [(x + a, y + b), (x - b, y + a), (x - a, y - b), (x + b, y - a)]
                )
            else:
                yield Point(x, y).buffer(a, quad_segs=8)
            # Strips overlap the corners or circular hubs by a finite amount.
            inset = a - cell.width if square else 0
            if i + 1 < cell.columns:
                yield box(x + inset, y + b - half, x + step - inset, y + b + half)
            if j + 1 < cell.rows:
                yield box(x - b - half, y + inset, x - b + half, y + step - inset)
            if i == 0:
                yield box(x - a - 1, y - b - half, x - inset, y - b + half)
            if i == cell.columns - 1:
                yield box(x + inset, y + b - half, x + a + 1, y + b + half)


def sheet(cell, minimum=0.8, *, as_built=False):
    cell.validate(minimum, as_built=as_built)
    holes = (cell.rows - 1) * (cell.columns - 1)
    if cell.family == "reentrant":
        shape = union_all(
            [line.buffer(cell.width / 2, quad_segs=3) for line in ribs(cell)]
        )
        holes += cell.rows * cell.columns
    else:
        shape = union_all(list(rotating_units(cell))).simplify(1e-6)
    if (
        not isinstance(shape, Polygon)
        or not shape.is_valid
        or len(shape.interiors) != holes
    ):
        raise ValueError("Disconnected sheet or unexpected openings")
    return shape
