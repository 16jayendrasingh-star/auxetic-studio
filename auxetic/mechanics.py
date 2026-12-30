"""Small-strain, unit-thickness plane stress under horizontal extension."""

from dataclasses import dataclass

import gmsh
import numpy as np
from skfem import Basis, ElementTriP2, ElementVector, MeshTri, condense, solve
from skfem.models.elasticity import linear_elasticity


def mesh_polygon(shape, size):
    if not np.isfinite(size) or size <= 0:
        raise ValueError("Mesh size must be positive")
    gmsh.initialize([], readConfigFiles=False)
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.add("sheet")
        geo = gmsh.model.geo
        loops = []
        for ring in [shape.exterior, *shape.interiors]:
            points = [geo.addPoint(x, y, 0, size) for x, y in ring.coords[:-1]]
            edges = [geo.addLine(a, b) for a, b in zip(points, points[1:] + points[:1])]
            loops.append(geo.addCurveLoop(edges))
        geo.addPlaneSurface(loops)
        geo.synchronize()
        mesh = gmsh.model.mesh
        mesh.generate(2)
        tags, xyz, _ = mesh.getNodes()
        _, triangles = mesh.getElementsByType(2)
        lookup = np.empty(int(tags.max()) + 1, dtype=int)
        lookup[tags] = np.arange(len(tags))
        return MeshTri(
            xyz.reshape(-1, 3)[:, :2].T.copy(),
            lookup[triangles].reshape(-1, 3).T.copy(),
        )
    finally:
        gmsh.finalize()


@dataclass
class Response:
    ratio: float
    stiffness: float
    imbalance: float
    mesh: MeshTri
    displacement: np.ndarray
    von_mises: np.ndarray


def equivalent_stress(grad, poisson, weights):
    """Area mean of plane-stress von Mises / E at element quadrature points."""
    ex, ey = grad[0, 0], grad[1, 1]
    sx = (ex + poisson * ey) / (1 - poisson**2)
    sy = (ey + poisson * ex) / (1 - poisson**2)
    shear = (grad[0, 1] + grad[1, 0]) / (2 * (1 + poisson))
    vm = np.sqrt(sx**2 - sx * sy + sy**2 + 3 * shear**2)
    return np.sum(vm * weights, axis=1) / weights.sum(axis=1)


def analyze(shape, size, poisson=0.35, strain=0.001):
    """Unit Young's modulus gives normalized apparent stiffness directly."""
    return analyze_mesh(mesh_polygon(shape, size), poisson, strain)


def analyze_mesh(mesh, poisson=0.35, strain=0.001, *, with_field=False):
    """Solve on an existing mesh, optionally retaining the P2 field for recovery."""
    basis = Basis(mesh, ElementVector(ElementTriP2()))
    lame = poisson / (1 - poisson**2)
    shear = 0.5 / (1 + poisson)
    matrix = linear_elasticity(lame, shear).assemble(basis)
    u, force, imbalance = tension(basis, matrix, strain)
    y = basis.doflocs[1]
    field = basis.interpolate(u)
    response = Response(
        float(gauge_ratio(basis, field)),
        float(force / (strain * np.ptp(y))),
        float(imbalance),
        mesh,
        u[basis.nodal_dofs],
        equivalent_stress(field.grad, poisson, basis.dx),
    )
    return (response, basis, field) if with_field else response


def gauge_ratio(basis, field):
    mesh = basis.mesh
    # Fit an affine displacement over the middle 60% of both dimensions.
    # Area weights keep dense junction meshes from dominating the fit.
    xy = np.asarray(basis.global_coordinates()).reshape(2, -1).T
    uv = np.asarray(field).reshape(2, -1).T
    relative = (xy - mesh.p.min(axis=1)) / np.ptp(mesh.p, axis=1)
    mask = np.all(abs(relative - 0.5) <= 0.3, axis=1)
    weights = np.sqrt(basis.dx.ravel()[mask, None])
    design = np.column_stack((xy[mask], np.ones(mask.sum())))
    gradient, _, rank, _ = np.linalg.lstsq(
        design * weights, uv[mask] * weights, rcond=None
    )
    if rank < 3 or gradient[0, 0] <= 0:
        raise ValueError("Invalid gauge response")
    return -gradient[1, 1] / gradient[0, 0]


def tension(basis, matrix, strain):
    """Apply the shared gripped-sheet boundary conditions to a stiffness matrix."""
    mesh = basis.mesh
    x = basis.doflocs[0]
    left = basis.get_dofs(lambda p: np.isclose(p[0], x.min(), rtol=0)).all("u^1")
    right = basis.get_dofs(lambda p: np.isclose(p[0], x.max(), rtol=0)).all("u^1")
    if not left.size or not right.size:
        raise ValueError("Vertical grip edges required")
    anchor = basis.nodal_dofs[1, mesh.p[0].argmin()]
    fixed = np.r_[left, right, anchor]
    u = np.zeros(basis.N)
    u[right] = strain * np.ptp(x)
    u = solve(*condense(matrix, np.zeros_like(u), x=u, D=fixed))
    reaction = matrix @ u
    force = reaction[right].sum()
    if not np.isfinite(force) or force <= 0:
        raise ValueError("Invalid axial reaction")
    imbalance = abs(force + reaction[left].sum()) / force
    return u, force, imbalance
