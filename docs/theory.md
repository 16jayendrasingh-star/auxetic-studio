# From rib geometry to an apparent Poisson’s ratio

The search predicts the **in-plane response of a finite gripped sheet**. A negative apparent ratio means that the local gauge expands transversely during axial extension. The base material can have a positive Poisson’s ratio because bending and rotation of the lattice change the gauge dimensions. A different gauge, number of cells or grip constraint can change the measured ratio.

## Geometry and units

The [geometry module](../auxetic/geometry.py) represents the solid cross-section as a polygon with holes. The re-entrant unit uses inclined length $l=5$ mm, post height $h=8$ mm, and inward angle $\theta$ in degrees. Its repeat distances are $2l\cos\theta$ and $2h-2l\sin\theta$. Buffered ribs overlap at junctions. The union area $A$ counts those overlaps once. Rotating squares and offset hubs use [different geometric constraints](../README.md#lattice-families-and-stress-maps).

Let $L$ and $H$ denote the bounding-box dimensions along loading and transverse directions. For constant depth $d$, volume is $Ad$ in mm³ and solid fraction is $A/(LH)$. The gross loaded area is $Hd$, including voids. Lengths use mm, forces use N and stresses and elastic moduli use MPa.

## Linear solve

The [nominal solver](../auxetic/mechanics.py) uses unit depth, isotropic $E=1$ MPa and $\nu_0=0.35$. Gmsh triangulates the polygon. Each triangle uses a quadratic displacement interpolation. With small strain $\epsilon=(\nabla u+\nabla u^T)/2$, plane stress gives

$$
\sigma = 2\mu\epsilon + \lambda_{ps}\operatorname{tr}(\epsilon) I,
\qquad \mu=\frac{E}{2(1+\nu_0)},\qquad
\lambda_{ps}=\frac{E\nu_0}{1-\nu_0^2}.
$$

Horizontal displacement is zero at the left grip and $0.001L$ at the right grip. One left vertex has zero vertical displacement to remove translation. The remaining vertical grip degrees of freedom can move. Free edges carry no applied traction. The solver assembles $K$ from the weak form and solves $K_{ff}u_f=-K_{fc}u_c$ for free degrees of freedom. It sums horizontal reactions from $Ku$ at each grip. The right reaction $R$ must be positive and $|R+R_{left}|/R$ must be at most $10^{-6}$.

## Gauge and force

Only quadrature points in the central 60% of both bounding-box spans contribute. For position $x_i$, displacement $u_i$ and area weight $w_i$, fit an affine displacement by minimizing

$$
\sum_i w_i \lVert u_i - Bx_i-b\rVert^2.
$$

Area weighting limits the influence of locally dense meshes. A rank-deficient fit or nonpositive axial gauge strain fails. The ratio uses the fitted local axial strain. The normalized stiffness $k$ uses the imposed gross strain $e=0.001$.

$$
\nu_{app}=-B_{yy}/B_{xx},\qquad k=\frac{R}{E H d e},
\qquad E_{app}=kE,\qquad F=kE H d e.
$$

For the [seed 7 example](release.md#reference-calculation), $k=0.20896017$, $H=38.4098$ mm and $d=3$ mm. Taking $E=3250$ MPa gives about 679 MPa apparent modulus and 78.3 N reaction at the prescribed displacement. These are linear predictions. Changing only $E$ scales reactions and stress without changing the displacement field or ratio.

## Search and refinement

The [search](../auxetic/search.py) ranks feasible nominal candidates by absolute target error. The 0.70 mm search and 0.45 mm refinement solutions must satisfy the stiffness floor of 0.046. The [verification module](../auxetic/verification.py) rechecks saved evidence at export. For coarse and fine results indexed by $c$ and $f$, refinement requires

$$
|\nu_f-\nu_c|\leq 0.02,\qquad |k_c/k_f-1|\leq 0.05.
$$

| Mode | Additional decision |
|---|---|
| Target GA or assisted search | Refined absolute target error at most 0.05. The surrogate only screens candidates. |
| NSGA-II | Minimize $(A,-k,\nu)$ and retain refined nondominated sheets with negative ratio at or below the chosen limit. |
| Robust GA | Bound the worst target error across three widths on two sheet sizes. [Six scenarios](numerics.md#robust-inverse-design) do not establish manufacturing yield. |

A mesh change is a numerical diagnostic. It gives no rigorous error bound. The stress map averages the von Mises equivalent stress over each element. Peak convergence is outside the acceptance checks.

## Scope of other models

The [nonlinear tensile curve](../auxetic/nonlinear.py) uses an effective 2D compressible neo-Hookean law. For deformation gradient $G=I+\nabla u$ and positive $J=\det G$, the first Piola stress is

$$
P=\mu G+(\lambda_{ps}\ln J-\mu)G^{-T}.
$$

This law recovers the nominal small-strain tangent. Large-strain material behavior, self-contact and damage remain uncalibrated. [Periodic, anisotropic, 3D and buckling studies](numerics.md) have separate boundary conditions and outputs. A linear eigenvalue cannot establish a safe load.

## Interpreting the evidence

1. **Numerical verification** uses a homogeneous rectangle, mesh comparisons, reaction balance and [independent triangles](numerics.md#independent-element-formulation). These tests check implementation and sensitivity.
2. **External comparison** uses [nine published ABS tests](literature.md) with reconstructed grips and gauge. All nine predicted excessive transverse expansion. [Sensitivity](sensitivity.md) and [uncertainty](uncertainty.md) describe the limits of that evidence.
3. **Physical validation** of generated sheets awaits traceable readings from independent specimens. The [study record](specimen-study.md) documents the intended comparison. Keep synthetic examples separate.

For reproducibility use [CITATION.cff](../CITATION.cff), the archive digest, run report, solver versions, design dimensions, mesh settings and gauge definition. Credit the original source of any experimental observations.
