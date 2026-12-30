"""Periodic plane stress with engineering shear and unit base modulus."""

from dataclasses import replace

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.linalg import splu
from shapely import Polygon, box
from skfem import Basis, ElementTriP2, ElementVector
from skfem.models.elasticity import linear_elasticity

from .geometry import sheet
from .mechanics import mesh_polygon


def periodic_cell(cell):
    """Cut one interior repeat, including both checkerboard parities."""
    dx, dy = cell.pitch
    if cell.family == "reentrant":
        x, y = 0.75 * dx, cell.height / 2
        block = replace(cell, rows=3, columns=3)
    else:
        x, y = 1.5 * dx, 1.5 * dy
        dx, dy = 2 * dx, 2 * dy
        block = replace(cell, rows=6, columns=6)
    shape = sheet(block).intersection(box(x, y, x + dx, y + dy))
    if (
        not isinstance(shape, Polygon)
        or not shape.is_valid
        or not np.allclose(shape.bounds, (x, y, x + dx, y + dy), atol=1e-8, rtol=0)
    ):
        raise ValueError("Invalid repeating cell")
    return shape


def periodic_map(basis, bounds):
    """Identify opposite P2 DOFs, including corners, then fix one translation."""
    coords = basis.doflocs[:, basis.split_indices()[0]]
    parent = np.arange(coords.shape[1])
    counts = []
    for axis in range(2):

        def side(value, axis=axis):
            ids = np.flatnonzero(abs(coords[axis] - value) < 1e-8)
            return ids[np.argsort(coords[1 - axis, ids])]

        low, high = side(bounds[axis]), side(bounds[axis + 2])
        if (
            len(low) < 3
            or len(low) != len(high)
            or not np.allclose(
                coords[1 - axis, low], coords[1 - axis, high], atol=1e-7, rtol=0
            )
        ):
            raise ValueError("Opposite boundary nodes do not match")
        parent[high] = parent[low]
        counts.append(len(low))
    _, ids = np.unique(parent, return_inverse=True)
    columns = np.empty(basis.N, dtype=int)
    for axis, dofs in enumerate(basis.split_indices()):
        columns[dofs] = 2 * ids + axis
    projection = csr_matrix((np.ones(basis.N), (np.arange(basis.N), columns)))
    return projection[:, 2:], counts


def directional(compliance, degrees):
    angle = np.deg2rad(degrees)
    c, s = np.cos(angle), np.sin(angle)
    axial = np.array([c * c, s * s, c * s])
    transverse = np.array([s * s, c * c, -c * s])
    strain = compliance @ axial
    return {
        "degrees": degrees,
        "E": float(1 / (axial @ strain)),
        "nu": float(-(transverse @ strain) / (axial @ strain)),
    }


def effective(shape, size, poisson=0.35):
    if not -1 < poisson < 0.5:
        raise ValueError("Invalid Poisson ratio")
    mesh = mesh_polygon(shape, size)
    basis = Basis(mesh, ElementVector(ElementTriP2()))
    projection, pairs = periodic_map(basis, shape.bounds)
    matrix = linear_elasticity(
        poisson / (1 - poisson**2), 0.5 / (1 + poisson)
    ).assemble(basis)
    # Unit macro strains (xx, yy, engineering xy) plus periodic fluctuations.
    affine = np.zeros((basis.N, 3))
    i, j = basis.split_indices()
    x, y = basis.doflocs[:, i] - np.array(shape.bounds[:2])[:, None]
    affine[i, 0], affine[j, 1] = x, y
    affine[i, 2], affine[j, 2] = y / 2, x / 2
    reduced = (projection.T @ matrix @ projection).tocsc()
    rhs = -projection.T @ (matrix @ affine)
    u = affine + projection @ splu(reduced).solve(rhs)
    forces = matrix @ u
    residual = np.linalg.norm(projection.T @ forces) / np.linalg.norm(matrix @ affine)
    area = np.prod(np.ptp(mesh.p, axis=1))
    # Average microscopic stresses over the gross area, including voids.
    columns = []
    for case in u.T:
        grad = basis.interpolate(case).grad
        ex, ey = grad[0, 0], grad[1, 1]
        stress = np.stack(
            [
                (ex + poisson * ey) / (1 - poisson**2),
                (ey + poisson * ex) / (1 - poisson**2),
                (grad[0, 1] + grad[1, 0]) / (2 * (1 + poisson)),
            ]
        )
        columns.append((stress * basis.dx).sum(axis=(1, 2)) / area)
    raw = np.column_stack(columns)
    norm = np.linalg.norm(raw)
    reciprocity = np.linalg.norm(raw - raw.T) / norm
    work = np.linalg.norm(raw - u.T @ forces / area) / norm
    checks = {
        "residual": float(residual),
        "reciprocity": float(reciprocity),
        "work_error": float(work),
    }
    stiffness = (raw + raw.T) / 2
    if (
        not np.isfinite(list(checks.values())).all()
        or max(checks.values()) > 1e-6
        or np.linalg.eigvalsh(stiffness).min() <= 0
    ):
        raise ValueError("Periodic equilibrium, energy or stability check failed")
    compliance = np.linalg.inv(stiffness)
    directions = [directional(compliance, degree) for degree in range(0, 180, 5)]
    return {
        "mesh_mm": size,
        "elements": int(mesh.nelements),
        "pairs": pairs,
        "solid_fraction": float(shape.area / area),
        "checks": checks,
        "C": stiffness.tolist(),
        "Ex": directions[0]["E"],
        "Ey": directions[18]["E"],
        "nu_xy": directions[0]["nu"],
        "nu_yx": directions[18]["nu"],
        "Gxy": float(1 / compliance[2, 2]),
        "directions": directions,
        "sampled_anisotropy": max(d["E"] for d in directions)
        / min(d["E"] for d in directions),
    }


def homogenize(cell):
    shape = periodic_cell(cell)
    coarse, fine = [effective(shape, size) for size in (0.45, 0.30)]
    changes = {k: abs(coarse[k] / fine[k] - 1) for k in ("Ex", "Ey", "Gxy")}
    ratios = {k: abs(coarse[k] - fine[k]) for k in ("nu_xy", "nu_yx")}
    return {
        "meshes": [coarse, fine],
        "relative_changes": changes,
        "ratio_changes": ratios,
        "converged": max(changes.values()) <= 0.05 and max(ratios.values()) <= 0.02,
    }
