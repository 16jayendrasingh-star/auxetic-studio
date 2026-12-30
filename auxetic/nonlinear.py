"""Displacement-controlled 2D compressible neo-Hookean membrane, unit E."""

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
from skfem import Basis, ElementTriP2, MeshTri

from .mechanics import gauge_ratio


def constitutive(F, nu=0.35):
    """First Piola stress and exact material derivative for an effective 2D law."""
    mu = 0.5 / (1 + nu)
    lam = nu / (1 - nu**2)
    J = np.linalg.det(F)
    if not np.isfinite(J).all() or np.min(J) <= 0:
        raise ValueError("Element inversion")
    G = np.linalg.inv(F).swapaxes(-2, -1)
    beta = (mu - lam * np.log(J))[..., None, None]
    P = mu * F - beta * G
    A = (
        mu * np.eye(4).reshape(2, 2, 2, 2)
        + lam * np.einsum("...ij,...kl->...ijkl", G, G)
        + beta[..., None, None] * np.einsum("...il,...kj->...ijkl", G, G)
    )
    return P, A


def tensile_curve(
    xy,
    triangles,
    maximum=0.05,
    steps=5,
    *,
    clamp=False,
    gauge=None,
    targets=None,
    material=None,
):
    """Quadratic triangles, reference-configuration integration and Newton updates."""
    if not 0 < maximum <= 0.10 or not 1 <= steps <= 20:
        raise ValueError("Invalid strain range")
    if material is None:
        material = constitutive
    uniform = targets is None
    if uniform:
        targets = [maximum * step / steps for step in range(1, steps + 1)]
    elif (
        not 1 <= len(targets) <= 20
        or not np.all(np.diff([0, *targets]) > 0)
        or not targets[-1] <= 0.10
    ):
        raise ValueError("Invalid tensile strain sequence")
    mesh = MeshTri(xy.T.copy(), triangles.T.copy())
    basis = Basis(mesh, ElementTriP2())
    nodes = basis.element_dofs.T
    dofs = (2 * nodes[:, :, None] + np.arange(2)).reshape(len(nodes), -1)
    grad = np.stack([v[0].grad for v in basis.basis]).transpose(2, 3, 0, 1)
    x, _y = basis.doflocs
    left = basis.get_dofs(lambda p: np.isclose(p[0], x.min(), rtol=0)).all() * 2
    right = basis.get_dofs(lambda p: np.isclose(p[0], x.max(), rtol=0)).all() * 2
    if not len(left) or not len(right):
        raise ValueError("Missing grips")
    lateral = np.r_[left + 1, right + 1] if clamp else [2 * mesh.p[0].argmin() + 1]
    free = np.setdiff1d(np.arange(2 * basis.N), np.r_[left, right, lateral])
    u = np.zeros(2 * basis.N)
    rows = np.repeat(dofs, 12, axis=1).ravel()
    cols = np.tile(dofs, (1, 12)).ravel()
    curve = []
    for index, strain in enumerate(targets):
        if index:
            u *= (index + 1) / index if uniform else strain / targets[index - 1]
        else:
            u[::2] = strain * (x - x.min())
        u[right] = strain * np.ptp(x)
        for iteration in range(18):
            F = np.eye(2) + np.einsum("eai,eqaj->eqij", u.reshape(-1, 2)[nodes], grad)
            P, A = material(F)
            local = np.einsum("eqij,eqaj,eq->eai", P, grad, basis.dx)
            r = np.bincount(dofs.ravel(), local.ravel(), minlength=u.size)
            force = r[right].sum()
            residual = np.linalg.norm(r[free]) / max(abs(force), 1e-12)
            if residual < 1e-7:
                break
            # Integrate grad(N_a)_j A_ijkl grad(N_b)_l for each element.
            temp = np.einsum("eqijkl,eqbl->eqijkb", A, grad)
            stiffness = np.einsum(
                "eqaj,eqijkb->eaibk", grad * basis.dx[:, :, None, None], temp
            )
            K = coo_matrix(
                (stiffness.ravel(), (rows, cols)), shape=(u.size, u.size)
            ).tocsr()
            u[free] -= spsolve(K[free][:, free], r[free])
        else:
            raise ValueError(
                "Newton iteration did not converge. Reduce maximum strain."
            )
        balance = abs(r[left].sum() + force) / max(abs(force), 1e-12)
        if force <= 0 or balance > 1e-5:
            raise ValueError("Unbalanced reactions")
        if gauge is None:
            fields = [basis.interpolate(v) for v in u.reshape(-1, 2).T]
            ratio = gauge_ratio(basis, np.array(fields))
        else:
            ratio = gauge(basis, u.reshape(-1, 2), strain)
        if not np.isfinite([ratio, force, balance, residual]).all():
            raise ValueError("Nonfinite tensile result")
        curve.append(
            {
                "strain": float(strain),
                "force_per_E_depth": float(force),
                "ratio": float(ratio),
                "iterations": iteration,
                "residual": float(residual),
                "imbalance": float(balance),
            }
        )
    return curve
