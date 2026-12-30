"""Small-strain plane stress for one uniform, in-plane material orientation."""

import argparse
import json
from dataclasses import asdict, dataclass
from math import isfinite
from pathlib import Path

import numpy as np
from skfem import Basis, BilinearForm, ElementTriP2, ElementVector

from .geometry import Cell, sheet
from .mechanics import gauge_ratio, mesh_polygon, tension
from .search import FINE, refinement_check, within_limit

SOURCE = "https://www.sistema.abcm.org.br/articleFiles/download/11343#page=3"
# Ferreira et al., COBEM 2017, Tables 1 and 2, average columns, MPa.
PROFILES = {
    "PLA": {"E1": 3376, "E2": 3125, "G12": 1092, "nu12": 0.331},
    "PLA+CF": {"E1": 7541, "E2": 3920, "G12": 1268, "nu12": 0.400},
}
STRAIN = 0.001


def number(value):
    return type(value) in (int, float) and -1e6 <= value <= 1e6 and isfinite(value)


@dataclass(frozen=True)
class Material:
    E1: float
    E2: float
    G12: float
    nu12: float
    degrees: float = 0

    def __post_init__(self):
        if not all(number(v) for v in asdict(self).values()):
            raise ValueError("Enter finite numeric properties")
        if min(self.E1, self.E2, self.G12) < 0.01 or not -180 <= self.degrees <= 180:
            raise ValueError("Use 0.01 to 1,000,000 MPa and an angle within ±180°")
        if 1 - self.nu12 * self.nu21 <= 1e-8:
            raise ValueError(
                "Unstable elastic constants. Require ν12² E2 / E1 below 1."
            )

    @property
    def nu21(self):
        return self.nu12 * self.E2 / self.E1

    def stiffness(self):
        """Transform global engineering strains into material axes by energy equivalence."""
        a = np.deg2rad(self.degrees)
        c, s = np.cos(a), np.sin(a)
        transform = np.array(
            [
                [c * c, s * s, c * s],
                [s * s, c * c, -c * s],
                [-2 * c * s, 2 * c * s, c * c - s * s],
            ]
        )
        compliance = np.array(
            [
                [1 / self.E1, -self.nu12 / self.E1, 0],
                [-self.nu12 / self.E1, 1 / self.E2, 0],
                [0, 0, 1 / self.G12],
            ]
        )
        return transform.T @ np.linalg.solve(compliance, transform)


def material(config):
    if not isinstance(config, dict):
        raise TypeError("Expected a material configuration")
    profile = config.get("profile")
    if profile == "isotropic" and set(config) == {"profile", "E1", "nu12"}:
        e, nu = config["E1"], config["nu12"]
        if not number(e) or not number(nu) or not -1 < nu < 0.5:
            raise ValueError("Isotropic ν must be between −1 and 0.5")
        return Material(e, e, e / (2 * (1 + nu)), nu)
    if profile == "custom" and set(config) == {
        "profile",
        "E1",
        "E2",
        "G12",
        "nu12",
        "degrees",
    }:
        return Material(**{k: v for k, v in config.items() if k != "profile"})
    if (
        isinstance(profile, str)
        and profile in PROFILES
        and set(config) == {"profile", "degrees"}
    ):
        return Material(**PROFILES[profile], degrees=config["degrees"])
    raise ValueError("Unknown profile or incorrect material inputs")


def strains(field):
    g = field.grad
    return np.stack([g[0, 0], g[1, 1], g[0, 1] + g[1, 0]])


def analyze(shape, size, mat, depth):
    if not number(depth) or depth <= 0:
        raise ValueError("Invalid specimen depth")
    basis = Basis(mesh_polygon(shape, size), ElementVector(ElementTriP2()))
    law = mat.stiffness()

    @BilinearForm
    def elasticity(u, v, w):
        return np.einsum("i...,ij,j...->...", strains(v), law, strains(u))

    matrix = elasticity.assemble(basis)
    u, force, imbalance = tension(basis, matrix, STRAIN)
    field = basis.interpolate(u)
    eps = strains(field)
    work = np.sum(np.einsum("i...,ij,j...->...", eps, law, eps) * basis.dx)
    length, height = np.ptp(basis.mesh.p, axis=1)
    row = {
        "mesh_mm": size,
        "ratio": float(gauge_ratio(basis, field)),
        "modulus_MPa": float(force / (height * STRAIN)),
        "force_N": float(force * depth),
        "imbalance": float(imbalance),
        "work_error": float(abs(work / (force * length * STRAIN) - 1)),
    }
    if (
        not np.isfinite(list(row.values())).all()
        or max(imbalance, row["work_error"]) > 1e-6
    ):
        raise ValueError("Material solve failed equilibrium or work check")
    return row


def study(report, config):
    mat = material(config)
    best = report.get("best")
    if not best:
        raise ValueError("Select a refined design")
    cell = Cell(**best["cell"])
    shape = sheet(cell)
    depth = report["depth_mm"]
    rows = []
    for size in (FINE, 0.30):
        rows.append(analyze(shape, size, mat, depth))
    a, b = [{"stiffness": r["modulus_MPa"], "ratio": r["ratio"]} for r in rows]
    check = refinement_check(a, b, report["target"])
    return {
        "profile": config["profile"],
        "source": SOURCE if config["profile"] in PROFILES else None,
        "properties": {**asdict(mat), "nu21": mat.nu21},
        "cell": asdict(cell),
        "depth_mm": depth,
        "strain": STRAIN,
        "meshes": rows,
        "ratio_change": check["ratio_change"],
        "modulus_change": check["stiffness_change"],
        "converged": check["converged"],
        "saved_ratio": best["ratio"],
        "target": report["target"],
        "upper_bound": report["method"] == "NSGA-II",
        "within_ratio_limit": (
            b["ratio"] < 0 and b["ratio"] <= report["target"]
            if report["method"] == "NSGA-II"
            else within_limit(check["error"], 0.05)
        )
        if check["converged"]
        else None,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument(
        "--profile", choices=[*PROFILES, "isotropic", "custom"], required=True
    )
    for key in ("E1", "E2", "G12", "nu12", "degrees"):
        parser.add_argument("--" + key, type=float)
    args = vars(parser.parse_args())
    path = args.pop("folder") / "report.json"
    config = {k: v for k, v in args.items() if v is not None}
    if config["profile"] != "isotropic":
        config.setdefault("degrees", 0)
    try:
        print(
            json.dumps(
                study(json.loads(path.read_bytes()), config), allow_nan=False, indent=2
            )
        )
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
