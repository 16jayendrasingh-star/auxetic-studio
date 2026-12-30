"""Three-dimensional elasticity on straight triangular prisms.

Use a quadratic triangle times powers of t = 2 z / depth, -1 <= t <= 1.
Through-thickness integration is exact for the polynomial fields.
"""

from dataclasses import dataclass

import numpy as np
from scipy.sparse import bmat, coo_matrix
from scipy.sparse.linalg import splu
from skfem import Basis, ElementTriP2

from .mechanics import gauge_ratio, mesh_polygon

STRAIN = 0.001
LEVELS = ((0.45, 2), (0.30, 3))


def moment(p):
    """Mean of t**p over the thickness."""
    return 0.0 if p < 0 or p % 2 else 1 / (p + 1)


def components(order, odd=False):
    # Symmetric extension uses even x,y and odd z displacements.
    return [
        (i, p) for i in range(3) for p in range(order + 1) if (p + (i == 2)) % 2 == odd
    ]


class Prism:
    def __init__(self, shape, depth, size, order, poisson=0.35):
        if not np.isfinite(depth) or depth <= 0 or not -1 < poisson < 0.5:
            raise ValueError("Invalid depth or Poisson ratio")
        if order not in (2, 3):
            raise ValueError("Use quadratic or cubic depth interpolation")
        self.depth, self.order, self.size = depth, order, size
        self.lame = poisson / ((1 + poisson) * (1 - 2 * poisson))
        self.mu = 0.5 / (1 + poisson)
        b = self.basis = Basis(mesh_polygon(shape, size), ElementTriP2(), intorder=6)
        self.volume = float(b.dx.sum() * depth)
        if not np.isclose(self.volume, shape.area * depth, rtol=1e-8, atol=1e-10):
            raise ValueError("Solid mesh volume mismatch")
        self.length, self.height = np.ptp(b.mesh.p, axis=1)
        x, y = b.doflocs
        self.ends = [
            b.get_dofs(lambda p, edge=edge: np.isclose(p[0], edge, rtol=0)).all()
            for edge in (x.min(), x.max())
        ]
        if any(len(nodes) < 3 for nodes in self.ends):
            raise ValueError("Missing solid grip face")
        self.anchors = [nodes[y[nodes].argmin()] for nodes in self.ends]
        # Scalar functions for dx, dy and value (dz acts on the depth factor).
        self.shapes = np.array(
            [[v[0].grad[0], v[0].grad[1], np.asarray(v[0])] for v in b.basis]
        ).transpose(1, 0, 2, 3)
        self.indices = np.broadcast_arrays(
            b.element_dofs[:, None, :], b.element_dofs[None, :, :]
        )
        self.products = [
            [self.integrate(i, j, 1.0) for j in range(3)] for i in range(3)
        ]

    def integrate(self, i, j, weight):
        values = np.einsum(
            "aeq,beq,eq->abe", self.shapes[i], self.shapes[j], self.basis.dx * weight
        )
        return coo_matrix(
            (values.ravel(), tuple(v.ravel() for v in self.indices)),
            shape=(self.basis.N,) * 2,
        ).tocsr()

    def factor(self, p, i):
        return 2 * p / self.depth if i == 2 else 1.0

    def elastic(self, parts):
        def block(a, b):
            i, p = a
            j, q = b

            def term(k, l):
                power = p + q - (k == 2) - (l == 2)
                scale = (
                    self.depth * moment(power) * self.factor(p, k) * self.factor(q, l)
                )
                return scale * self.products[k][l]

            result = self.lame * term(i, j) + self.mu * term(j, i)
            if i == j:
                result += self.mu * sum(term(k, k) for k in range(3))
            return result

        return bmat([[block(a, b) for b in parts] for a in parts], format="csr")

    def free(self, parts):
        mask = np.ones((len(parts), self.basis.N), dtype=bool)
        for row, (i, p) in enumerate(parts):
            if i == 0 or (i == 2 and p == 0):
                mask[row, np.concatenate(self.ends)] = False
            if i == 1 and p == 0:
                mask[row, self.anchors] = False
        return mask.ravel()

    def gradient(self, parts, u):
        """Coefficients of displacement gradient at in-plane quadrature points."""
        grad = np.zeros((self.order + 1, 3, 3, *self.basis.dx.shape))
        for (i, p), values in zip(parts, u.reshape(len(parts), -1), strict=True):
            field = self.basis.interpolate(values)
            grad[p, i, :2] = field.grad
            if p:
                grad[p - 1, i, 2] = self.factor(p, 2) * field
        return grad

    def stress(self, grad):
        stress = self.mu * (grad + grad.swapaxes(1, 2))
        trace = sum(grad[:, k, k] for k in range(3))
        for i in range(3):
            stress[:, i, i] += self.lame * trace
        return stress


@dataclass
class Extension:
    summary: dict
    stress: np.ndarray
    displacement: np.ndarray


def extension(prism):
    parts = components(prism.order)
    matrix = prism.elastic(parts)
    free = prism.free(parts)
    left, right = prism.ends
    u = np.zeros(matrix.shape[0])
    # (x,0) is the first component. All higher axial powers vanish at the grips.
    u[right] = prism.length * STRAIN
    u[free] = splu(matrix[free][:, free].tocsc()).solve(-(matrix @ u)[free])
    reactions = matrix @ u
    force = reactions[right].sum()
    if not np.isfinite(force) or force <= 0:
        raise ValueError("Invalid solid reaction")
    grad = prism.gradient(parts, u)
    stress = prism.stress(grad)
    work = prism.depth * sum(
        moment(p + q) * np.einsum("ijeq,ijeq,eq->", g, s, prism.basis.dx)
        for p, g in enumerate(grad)
        for q, s in enumerate(stress)
        if moment(p + q)
    )
    mean = np.zeros((2, prism.basis.N))
    for (i, p), values in zip(parts, u.reshape(len(parts), -1), strict=True):
        if i < 2:
            mean[i] += moment(p) * values
    ratio = gauge_ratio(
        prism.basis, np.array([prism.basis.interpolate(v) for v in mean])
    )
    summary = {
        "mesh_mm": prism.size,
        "depth_order": prism.order,
        "prisms": int(prism.basis.nelems),
        "volume_mm3": prism.volume,
        "ratio": float(ratio),
        "stiffness": float(force / (prism.height * prism.depth * STRAIN)),
        "force_per_MPa_N": float(force),
        "imbalance": float(abs(force + reactions[left].sum()) / force),
        "work_error": float(abs(work / (force * prism.length * STRAIN) - 1)),
        "residual": float(np.linalg.norm(reactions[free]) / force),
    }
    if (
        not np.isfinite(list(summary.values())).all()
        or max(summary[k] for k in ("work_error", "imbalance", "residual")) > 1e-6
    ):
        raise ValueError("Solid equilibrium or energy check failed")
    return Extension(summary, stress, u)


def solid_study(shape, depth):
    rows = [extension(Prism(shape, depth, h, p)).summary for h, p in LEVELS]
    a, b = rows
    ratio = abs(a["ratio"] - b["ratio"])
    stiffness = abs(a["stiffness"] / b["stiffness"] - 1)
    return {
        "depth_mm": depth,
        "base_nu": 0.35,
        "strain": STRAIN,
        "meshes": rows,
        "ratio_change": ratio,
        "stiffness_change": stiffness,
        "converged": ratio <= 0.02 and stiffness <= 0.05,
    }
