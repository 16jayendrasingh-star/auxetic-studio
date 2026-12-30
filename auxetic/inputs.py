"""Shared search rules. The web form adds limits for interactive workloads."""

from math import isfinite

from .geometry import FAMILIES

TOLERANCES = (25, 50, 100, 150, 200)
WEB_LIMITS = {
    "target": (-2, 0),
    "minimum": (0.8, 1.59),
    "depth": (0.1, 20),
    "seed": (0, 999999),
    "generations": (1, 30),
}


def validate_search(
    target,
    seed,
    minimum,
    generations,
    family="reentrant",
    assisted=False,
    pareto=False,
    robust_um=0,
    random=False,
):
    if family not in FAMILIES or (assisted and family != "reentrant"):
        raise ValueError("Assisted search requires the re-entrant family.")
    if type(robust_um) is not int or robust_um not in (0, *TOLERANCES):
        raise ValueError("Unsupported width variation.")
    if any(type(flag) is not bool for flag in (assisted, pareto, random)):
        raise ValueError("Search mode flags must be boolean.")
    if sum((random, pareto, assisted, bool(robust_um))) > 1:
        raise ValueError("Select only one search mode.")
    if not isfinite(target):
        raise ValueError("Target must be finite.")
    if type(seed) is not int or seed < 0:
        raise ValueError("Seed must be a nonnegative integer.")
    if type(generations) is not int or generations < 1:
        raise ValueError("Generations must be a positive integer.")
    if not 0.8 <= minimum < 1.6:
        raise ValueError("Minimum width must be at least 0.8 and below 1.6 mm.")
    if minimum + robust_um / 1000 > 1.6:
        raise ValueError("Minimum width plus variation must be at most 1.6 mm.")


def validate_run(data, *, web=False):
    optional = {"assisted", "family", "robust_um", "pareto"}
    if not isinstance(data, dict) or data.keys() - optional != WEB_LIMITS.keys():
        raise ValueError("Missing or unexpected run parameters.")
    for key, (low, high) in WEB_LIMITS.items():
        value = data[key]
        if type(value) not in (int, float) or (web and not low <= value <= high):
            raise ValueError(f"{key} must be a number between {low} and {high}.")
    inputs = data.copy()
    depth = inputs.pop("depth")
    if not isfinite(depth) or depth <= 0:
        raise ValueError("Depth must be finite and positive.")
    validate_search(**inputs)
    return inputs
