"""Independent constant-strain triangles for finite-sheet cross-checks."""

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve

from .mechanics import analyze_mesh, mesh_polygon
from .search import FINE, refinement_check


def elements(mesh, poisson):
    """Return areas, strain-displacement operators, constitutive law and DOFs."""
    if not -1 < poisson < 0.5:
        raise ValueError("Invalid isotropic Poisson ratio")
    nodes = mesh.t.T
    x, y = mesh.p[:, nodes]
    dx = np.roll(x, -1, axis=1) - np.roll(x, 1, axis=1)
    dy = np.roll(y, -1, axis=1) - np.roll(y, 1, axis=1)
    det = (x * dy).sum(axis=1)
    if not np.all(np.isfinite(det)) or np.any(det == 0):
        raise ValueError("Degenerate triangle")
    b = np.zeros((len(nodes), 3, 6))
    b[:, 0, ::2] = b[:, 2, 1::2] = dy
    b[:, 1, 1::2] = b[:, 2, ::2] = -dx
    b /= det[:, None, None]
    law = np.array([[1, poisson, 0], [poisson, 1, 0], [0, 0, (1 - poisson) / 2]]) / (
        1 - poisson**2
    )
    dofs = (2 * nodes[:, :, None] + np.arange(2)).reshape(-1, 6)
    return abs(det) / 2, b, law, dofs


def ratio_from_nodes(mesh, u, area):
    # Three symmetric degree-two points per triangle, independently fitted
    # using centered, area-weighted covariance in the central gauge.
    weights = np.eye(3) / 2 + 1 / 6
    xy = (weights @ mesh.p.T[mesh.t.T]).reshape(-1, 2)
    uv = (weights @ u.reshape(-1, 2)[mesh.t.T]).reshape(-1, 2)
    lo = mesh.p.min(axis=1)
    span = np.ptp(mesh.p, axis=1)
    inside = (abs((xy - lo) / span - 0.5) <= 0.3).all(axis=1)
    w = np.repeat(area, 3)[inside]
    if len(w) < 3:
        raise ValueError("Insufficient gauge points")
    x = xy[inside] - np.average(xy[inside], axis=0, weights=w)
    gram = x.T * w
    gradient = np.linalg.solve(gram @ x, gram @ uv[inside])
    if gradient[0, 0] <= 0:
        raise ValueError("Invalid axial strain")
    return -gradient[1, 1] / gradient[0, 0]


def linear_triangle(mesh, poisson=0.35, strain=0.001):
    if not np.isfinite(strain) or strain <= 0:
        raise ValueError("Positive finite strain required")
    area, b, law, dofs = elements(mesh, poisson)
    local = area[:, None, None] * (b.transpose(0, 2, 1) @ law @ b)
    i, j = np.broadcast_arrays(dofs[:, :, None], dofs[:, None, :])
    matrix = coo_matrix(
        (local.ravel(), (i.ravel(), j.ravel())), shape=(mesh.p.size,) * 2
    ).tocsr()
    x, y = mesh.p
    left, right = [
        2 * np.flatnonzero(abs(x - edge) < 1e-8) for edge in (x.min(), x.max())
    ]
    if min(len(left), len(right)) < 2:
        raise ValueError("Missing grip")
    free = np.ones(mesh.p.size, dtype=bool)
    free[np.r_[left, right, left[0] + 1]] = False
    u = np.zeros(mesh.p.size)
    extension = strain * np.ptp(x)
    u[right] = extension
    u[free] = spsolve(matrix[free][:, free], -(matrix @ u)[free])
    forces = matrix @ u
    force = forces[right].sum()
    if not np.isfinite(force) or force <= 0:
        raise ValueError("Invalid reaction")
    eps = np.einsum("ijk,ik->ij", b, u[dofs])
    energy = 0.5 * np.sum(area[:, None] * eps * (eps @ law))
    result = {
        "ratio": float(ratio_from_nodes(mesh, u, area)),
        "stiffness": float(force / (np.ptp(y) * strain)),
        "imbalance": float(abs(force + forces[left].sum()) / force),
        "energy": float(energy),
        "work_error": float(abs(2 * energy / (extension * force) - 1)),
        "elements": int(mesh.nelements),
    }
    if (
        not np.isfinite(list(result.values())).all()
        or max(result["imbalance"], result["work_error"]) > 1e-6
    ):
        raise ValueError("Triangle balance or energy check failed")
    return result


def compare(shape):
    mesh = mesh_polygon(shape, FINE)
    linear = []
    for level in range(3):
        if level:
            mesh = mesh.refined()
        linear.append(linear_triangle(mesh))
    quadratic = []
    for size in (FINE, 0.30):
        result = analyze_mesh(mesh_polygon(shape, size))
        if (
            result.imbalance > 1e-6
            or not np.isfinite([result.ratio, result.stiffness, result.imbalance]).all()
        ):
            raise ValueError("Unreliable quadratic solve")
        quadratic.append(
            {
                "mesh_mm": size,
                "ratio": result.ratio,
                "stiffness": result.stiffness,
                "imbalance": result.imbalance,
                "elements": int(result.mesh.nelements),
            }
        )

    def difference(a, b):
        check = refinement_check(a, b.copy(), 0)
        return {k: check[k] for k in ("ratio_change", "stiffness_change", "converged")}

    checks = {
        "linear_refinement": difference(*linear[-2:]),
        "quadratic_refinement": difference(*quadratic),
        "between_methods": difference(linear[-1], quadratic[-1]),
    }
    return {
        "linear": linear,
        "quadratic": quadratic,
        "checks": checks,
        "agreement": all(c["converged"] for c in checks.values()),
    }
