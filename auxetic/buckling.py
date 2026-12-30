"""Linear bifurcation under proportional end shortening of a perfect solid."""

import numpy as np
from scipy.sparse import bmat
from scipy.sparse.linalg import LinearOperator, eigsh, splu

from .solid import STRAIN, Prism, components, extension, moment

LEVELS = ((0.70, 2), (0.45, 3))


def geometric_blocks(prism, stress):
    """Initial stress contribution for one scalar displacement component.

    Compression reverses the extension stresses. Assemble minus the compression
    contribution, so the largest positive eigenvalue gives the first load.
    """
    blocks = {}
    for p in range(prism.order + 1):
        for q in range(p, prism.order + 1, 2):
            terms = []
            for i in range(3):
                for j in range(3):
                    scale = prism.depth * prism.factor(p, i) * prism.factor(q, j)
                    if not scale:
                        continue
                    power = p + q - (i == 2) - (j == 2)
                    weight = sum(
                        moment(power + k) * s[i, j] for k, s in enumerate(stress)
                    )
                    terms.append(prism.integrate(i, j, scale * weight))
            block = sum(terms)
            blocks[p, q] = block
            blocks[q, p] = block.T
    return blocks


def eigenmode(prism, blocks, odd):
    parts = components(prism.order, odd)
    free = prism.free(parts)
    k = prism.elastic(parts)[free][:, free].tocsc()
    g = bmat(
        [[blocks[p, q] if i == j else None for j, q in parts] for i, p in parts],
        format="csr",
    )[free][:, free]
    factor = splu(k)
    inv = LinearOperator(k.shape, matvec=factor.solve, dtype=float)
    initial = np.random.default_rng(0).standard_normal(k.shape[0])
    values, vectors = eigsh(
        g, k=1, M=k, Minv=inv, which="LA", v0=initial, ncv=16, tol=1e-9, maxiter=200
    )
    value = values[0]
    if not np.isfinite(value) or value <= 0:
        raise ValueError("No positive compressive mode found")
    vec = vectors[:, 0]
    elastic = k @ vec
    residual = np.linalg.norm(elastic - (g @ vec) / value) / np.linalg.norm(elastic)
    if not np.isfinite(residual) or residual > 1e-6:
        raise ValueError("Buckling eigenvector failed equilibrium")
    mode = np.zeros(free.size)
    mode[free] = vec
    return {
        "symmetry": "antisymmetric" if odd else "symmetric",
        "factor": float(1 / value),
        "eigen_residual": float(residual),
    }, mode


def surface(prism, odd, mode):
    """Sample the top face at triangle vertices for a normalized mode preview."""
    b = prism.basis
    displacement = np.zeros((3, b.N))
    for (i, _), v in zip(
        components(prism.order, odd), mode.reshape(-1, b.N), strict=True
    ):
        displacement[i] += v
    u = displacement[:, b.nodal_dofs[0]]
    u /= np.linalg.norm(u, axis=0).max()
    return {
        "xy_mm": b.mesh.p.T.tolist(),
        "triangles": b.mesh.t.T.tolist(),
        "normalized_xyz": u.T.tolist(),
    }


def critical(prism, preview=False):
    state = extension(prism)
    blocks = geometric_blocks(prism, state.stress)
    modes = [eigenmode(prism, blocks, odd) for odd in (False, True)]
    index = min(range(2), key=lambda i: modes[i][0]["factor"])
    lead, mode = modes[index]
    for info, _ in modes:
        info["strain"] = info["factor"] * STRAIN
        info["force_per_MPa_N"] = info["factor"] * state.summary["force_per_MPa_N"]
    row = {**state.summary, "modes": [info for info, _ in modes], "first": lead}
    if preview:
        row["surface"] = surface(prism, bool(index), mode)
    return row


def buckling_study(shape, depth):
    rows = [
        critical(Prism(shape, depth, h, p), preview=i == 1)
        for i, (h, p) in enumerate(LEVELS)
    ]
    a, b = rows
    force_change = abs(
        a["first"]["force_per_MPa_N"] / b["first"]["force_per_MPa_N"] - 1
    )
    strain_change = abs(a["first"]["strain"] / b["first"]["strain"] - 1)
    same = a["first"]["symmetry"] == b["first"]["symmetry"]
    return {
        "depth_mm": depth,
        "base_nu": 0.35,
        "reference_strain": STRAIN,
        "meshes": rows,
        "force_change": force_change,
        "strain_change": strain_change,
        "same_symmetry": same,
        "converged": same and max(force_change, strain_change) <= 0.05,
    }
