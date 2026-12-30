"""Local refinement of a finite sheet using recovered plane stresses."""

import numpy as np

from .mechanics import analyze_mesh, mesh_polygon
from .search import FINE, refinement_check


def indicators(basis, field, poisson=0.35):
    """Squared stress recovery discrepancy integrated over each triangle."""
    grad = field.grad
    ex, ey = grad[0, 0], grad[1, 1]
    stress = np.stack(
        [
            (ex + poisson * ey) / (1 - poisson**2),
            (ey + poisson * ex) / (1 - poisson**2),
            (grad[0, 1] + grad[1, 0]) / (2 * (1 + poisson)),
        ]
    )
    # P2 displacements give linear stresses. Recover continuous nodal values
    # by area-weighted averaging of the discontinuous element extrapolations.
    x, y = basis.X
    bary = np.stack([1 - x - y, x, y])
    vertices = stress @ np.linalg.pinv(bary)
    mesh = basis.mesh
    ids = mesh.t.T.ravel()
    weights = np.repeat(basis.dx.sum(axis=1), 3)
    total = np.bincount(ids, weights)
    recovered = np.array(
        [
            np.bincount(ids, weights * component.ravel()) / total
            for component in vertices
        ]
    )
    diff = stress - recovered[:, mesh.t.T] @ bary
    return ((diff[0] ** 2 + diff[1] ** 2 + 2 * diff[2] ** 2) * basis.dx).sum(axis=1)


def refine(shape, *, size=FINE, max_steps=5, max_elements=40000):
    if (
        type(max_steps) is not int
        or max_steps < 1
        or type(max_elements) is not int
        or max_elements < 1
    ):
        raise ValueError("Positive integer refinement limits required")
    mesh = mesh_polygon(shape, size)
    rows = []
    stable = 0
    reason = "step limit"
    for step in range(max_steps):
        if mesh.nelements > max_elements:
            reason = "element limit"
            break
        response, basis, field = analyze_mesh(mesh, with_field=True)
        errors = indicators(basis, field)
        row = {
            "ratio": response.ratio,
            "stiffness": response.stiffness,
            "imbalance": response.imbalance,
            "elements": int(mesh.nelements),
            "recovery_norm": float(np.sqrt(errors.sum())),
        }
        if not np.isfinite(list(row.values())).all() or response.imbalance > 1e-6:
            raise ValueError("Unreliable adaptive solve")
        if rows:
            refinement_check(rows[-1], row, 0)
            del row["error"]
            stable = stable + 1 if row["converged"] else 0
        rows.append(row)
        if stable >= 2:
            reason = "two stable refinements"
            break
        if step + 1 < max_steps:
            count = max(1, mesh.nelements // 5)
            marked = np.argsort(-errors, kind="stable")[:count]
            mesh = mesh.refined(marked)
    return {"converged": stable >= 2, "reason": reason, "steps": rows}
