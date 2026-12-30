# Numerical checks

These optional checks use the saved cell geometry. They leave the optimizer, acceptance decision and artifacts unchanged. The examples below use 3 × 3 designs from [the published mesh study](convergence.csv), with angles 8.885945°, 11.44592° and 26.898944° for the demo, squares and hubs respectively. Lengths are mm. Linear plane stress uses E = 1 MPa and base ν = 0.35. No measurements are involved.

## Adaptive finite sheet

Run `uv run python -m auxetic.numerics adaptive runs/demo` or substitute an individual Pareto design folder. Redirect stdout to save the JSON history.

The 0.45 mm starting mesh uses the original quadratic solver. Each triangle has a linear stress field. Extrapolate stresses to vertices, area-average across neighboring triangles, then integrate the squared tensor difference from this continuous field. Mark the highest 20% by element contribution and complete conforming bisections. The recovery norm is the square root of the summed contributions. It guides refinement and does not bound the error in ν or peak stress.

Stop after two consecutive changes within 0.02 in ν and 5% in normalized stiffness, with reaction imbalance ≤ 1e−6. At most five solves and 40,000 triangles per solve. A limit without stability returns an unresolved result. Review the full history because small successive changes can accumulate.

| Design | Initial ν | First refinement | Second refinement | Final triangles |
|---|---:|---:|---:|---:|
| Demo | −0.51721 | −0.53337 | −0.54103 | 26,496 |
| Squares | −0.49825 | −0.50020 | −0.50115 | 22,324 |
| Hubs | −0.48983 | −0.47455 | −0.47548 | 28,587 |

The hub passed this local refinement sequence but missed the earlier uniform mesh threshold. Both observations remain relevant. These results depend on mesh sequence, grip and gauge.

## Independent element formulation

Run `uv run python -m auxetic.numerics benchmark runs/demo`. Allow more memory than a normal search evaluation. The linear triangle sequence quadruples the element count twice from the 0.45 mm mesh. The demo reaches 120,512 elements. Quadratic solves use 0.45 and 0.30 mm. Both methods use the same geometry, Gmsh and loading assumptions. The second implementation assembles constant-strain triangles with NumPy and SciPy, selects grips by vertex location and fits the gauge independently with three quadrature points. This checks discretization and implementation within a shared model.

The linear solver compares integrated strain energy with half the final reaction times imposed extension. Relative energy and force residuals must be ≤ 1e−6. Tests cover rigid motion, pure shear and exact uniaxial tension at four base Poisson ratios. All three comparisons below require |Δν| ≤ 0.02 and a stiffness change ≤ 5%. Each stiffness change uses the second result as denominator.

| Design | Finest linear ν | Finest quadratic ν | Linear refinement Δν magnitude | Quadratic refinement Δν magnitude | Overall agreement |
|---|---:|---:|---:|---:|---|
| Demo | −0.51919 | −0.52844 | 0.03294 | 0.01123 | Unresolved |
| Squares | −0.49690 | −0.49985 | 0.00392 | 0.00160 | Yes |
| Hubs | −0.47016 | −0.46944 | 0.01406 | 0.02039 | Unresolved |

All finest pairs agree within the comparison limits, yet only the square example passes both refinement checks too. More refinement would be needed to establish stability for the other two examples.

## Periodic homogenization

Run `uv run python -m auxetic.numerics periodic runs/demo`. This answers how an ideal repeated pattern responds far from grips. The finite-sheet target remains a separate question.

Cut one interior pitch in each direction for re-entrant cells or two in each direction for alternating squares and hubs. Pair opposite vertices and quadratic edge midpoints by transverse coordinate within 1e−7 mm. Reject unmatched meshes. Identify the fluctuation degrees of freedom and fix both components of one representative point to remove translation. Apply three affine strain bases with engineering shear, solving for periodic displacement fluctuations. Average stress over the gross repeat area, treating voids as zero stress.

The JSON matrix C uses xx, yy, xy order. Check raw symmetry and agreement with integrated work before symmetrizing. Equilibrium uses the projected residual relative to the full affine force norm. All three relative residuals must be ≤ 1e−6 and the stiffness must be positive definite. Invert C for uniaxial stress responses. νxy is transverse y contraction per axial x strain. Moduli are normalized by base E. Sample every 5° over a half-turn. The sampled maximum/minimum E ratio approximates anisotropy. Off-axis samples have no separate convergence guarantee.

| Design, 0.30 mm | Ex | Ey | Gxy | νxy | νyx | Sampled E ratio |
|---|---:|---:|---:|---:|---:|---:|
| Demo | 0.18843 | 0.03690 | 0.00495 | −0.56401 | −0.11045 | 11.44 |
| Squares | 0.09801 | 0.09801 | 0.01899 | −0.49215 | −0.49215 | 2.04 |
| Hubs | 0.06214 | 0.06214 | 0.01365 | −0.68582 | −0.68582 | 1.98 |

All three examples met the 0.45 to 0.30 mm limits of 5% for each axial and shear modulus and 0.02 for each axial Poisson ratio. The demo finite sheet and periodic predictions differ enough to change whether ν is within −0.50 ± 0.05. Choose the model based on the specimen.

During testing the uniform solid exposed an ill-conditioned residual normalization by a nearly zero correction load. The full affine force reference fixed this. Joining translated copies for the doubled-cell test also produced a spurious edge around 8e−16 mm. The test fixture now removes seam artifacts and checks symmetric difference area below 1e−10 mm² before meshing. Solver acceptance limits stayed unchanged.

## Robust inverse design

The optional **Robust target** GA minimizes the maximum absolute difference from the requested ν over six gripped specimens. Each candidate uses a 3 × 3 and a 4 × 4 sheet at nominal link width and both uniform width offsets. It keeps cell dimensions fixed between sheet sizes. The outer dimensions therefore change. Choose ±25, 50, 100, 150 or 200 µm. Nominal width ranges from the specified minimum plus the offset magnitude to 1.6 mm. The wider as-built case can exceed 1.6 mm.

1. Evaluate all six geometries on the 0.70 mm search mesh. Constrain the smallest normalized stiffness to at least 0.046. Cache identical candidate geometries. The progress graph reports the best feasible worst error by generation.
2. Refine up to three feasible candidates at 0.45 mm. The nominal 3 × 3 sheet retains the original acceptance rules. Other scenarios that fail mesh agreement get one 0.30 mm retry against the 0.45 mm result. Require |Δν| ≤ 0.02, relative stiffness change ≤ 5%, and force imbalance ≤ 1e−6. A missing solve or unresolved case prevents acceptance.
3. Try one local width correction on the leading resolved design. Estimate the derivative of the midpoint of the two extreme responses using centered width differences on their respective sizes. Shift that midpoint toward the target, limiting the width step to one offset and respecting the nominal bounds. Skip a flat derivative or duplicate. Screen the new candidate and refine it only if feasible. No derivative estimate counts as a solver result.
4. Prefer resolved, sufficiently stiff finalists. Rank by worst error, breaking ties by nominal error. Export the nominal STL only when every scenario meets the target within 0.05 and passes the constraints. Recheck scenario identities, mesh records and acceptance arithmetic on download.

The report stores candidate sets under `history`, the optional extra screening record under `correction`, and refined records under `checks`. Each has a `scenarios` array for successful screens or refinements. The GA evaluation count excludes correction and refinement. `best.error` describes the nominal design and `best.worst_error` summarizes the six resolved cases. A missed search can retain a diagnostic design.

### Re-entrant case study

Run `uv run python -m auxetic --robust-um 25 --seed 7 --generations 5 --target -0.5 --out runs/robust-example` with a fresh output directory. Compare with the default seed 7 demo. Both searches use 40 GA candidates. Robust search spends substantially more solves per candidate plus a separate width correction. The observed robust search took 76.7 seconds on this host, excluding export.

| Quantity | Original GA | Robust GA |
|---|---:|---:|
| Angle (degrees) | 8.885945 | 8.885434 |
| Nominal width (mm) | 1.499132 | 1.516551 |
| Nominal 3 × 3 ν at 0.45 mm | −0.51721 | −0.49772 |
| Largest error at common 0.30 mm | 0.05747 | 0.03721 |
| Cases within limits at 0.30 mm | 4/6 | 6/6 |

The first robust search without the correction missed tolerance at 0.05398. Its leading width of 1.502216 mm was adjusted to 1.516551 mm and re-evaluated. [All 12 common-mesh comparisons](robust.csv) include both 0.45 and 0.30 mm results. All pairs met mesh agreement. The original design missed the target at the narrower width on both sheet sizes.

This is a single simulated example with unequal solve budgets. It does not establish general superiority, predict manufacturing yield or cover every intermediate width. Local defects, uncertain material properties, larger sheets and physical tests remain outside this mode. Periodic results are separate from this finite-specimen objective.

## Material-specific mechanics

The study re-solves the saved nominal sheet in small-strain plane stress at 0.1% axial extension. Its global material axes are uniform across the sheet. The alternative isotropic model accepts E and ν. The orthotropic model accepts E₁, E₂, G₁₂, ν₁₂ and an angle in degrees counterclockwise from the tensile x direction to material axis 1. The moduli use MPa.

### Profile provenance

[Ferreira, Amatte, Dutra and Bürger, COBEM 2017, Tables 1 and 2, page 3](https://www.sistema.abcm.org.br/articleFiles/download/11343#page=3) report the following coupon averages. These profiles are separate from the existing vendor modulus presets.

| Profile | E₁ | E₂ | G₁₂ | ν₁₂ | Derived ν₂₁ |
|---|---:|---:|---:|---:|---:|
| PLA | 3376 | 3125 | 1092 | 0.331 | 0.30639 |
| PLA+CF | 7541 | 3920 | 1268 | 0.400 | 0.20793 |

To maintain a symmetric elastic compliance, the solver uses ν₂₁ = ν₁₂ E₂ / E₁. This deliberately differs from fitting both measured Poisson ratios independently. The measured coupon values cannot establish the properties of a user's printed lattice. The material axes do not follow individual toolpaths. Layer interfaces, voids, plasticity, damage, large strain and buckling are excluded.

### Formulation and checks

Use engineering shear strain. In local coordinates the normal compliance terms are 1/E₁, 1/E₂ and −ν₁₂/E₁, with shear compliance 1/G₁₂. Require positive moduli and 1 − ν₁₂ν₂₁ above 1e−8. Rotate the stiffness with the engineering strain transformation T as Tᵀ C T. Integrate the quadratic element bilinear form with this matrix. Apply the original grips and gauge fit. Divide the reaction per unit depth by gross sheet height and axial strain for the apparent sheet modulus. Multiply the reaction per unit depth by the saved depth for force in N.

Reject force imbalance or relative work mismatch above 1e−6. Compare the 0.45 and 0.30 mm meshes using 0.02 absolute change in ν and 5% relative change in sheet modulus. An unresolved pair has no ratio verdict. A resolved pair checks the fine-mesh ratio against the original target or Pareto upper bound. This does not recheck the optimizer's stiffness floor or all six robust scenarios. Saved ν is shown for comparison at 0.45 mm.

### Results

[All 26 simulations](material-response.csv) use the three saved examples described above. Eleven of thirteen pairs met both mesh criteria. The 0° and 45° PLA+CF hub cases remained unresolved. For the re-entrant demo with 3 mm depth, the 0.30 mm mesh gave the following results.

| Material | Angle | Apparent ν | Sheet modulus (MPa) | Force (N) |
|---|---:|---:|---:|---:|
| Isotropic E = 3250 MPa, ν = 0.35 | — | −0.52844 | 676.45 | 77.95 |
| PLA | 0° | −0.54209 | 699.42 | 80.59 |
| PLA+CF | 0° | −0.57673 | 1527.46 | 176.01 |
| PLA+CF | 45° | −0.47139 | 788.61 | 90.87 |
| PLA+CF | 90° | −0.56203 | 816.35 | 94.07 |

For this demo only the 45° case among those three PLA+CF orientations met −0.50 ± 0.05. The comparison is simulated. Verify actual material properties and toolpath orientation before drawing conclusions about a physical specimen.

## Solid extension and linear buckling

Run `uv run python -m auxetic.numerics solid runs/demo` or `uv run python -m auxetic.numerics buckling runs/demo`. Both consume the saved nominal cell and extrusion depth. They rebuild the geometry from the parameters. Neither consumes an STL, the orthotropic inputs or measured data. Results are isolated from the original acceptance decision.

### Solid formulation and boundary conditions

The undeformed domain is a straight extrusion including all openings. Each triangular prism uses quadratic interpolation on the triangle and one polynomial expansion across the full thickness. The through-depth coordinate t runs from −1 to 1. Integrate its powers exactly using zero mean for odd powers and 1/(p+1) for even power p. Degree-six triangle quadrature covers the in-plane products. The full 3D isotropic constitutive law uses E = 1 MPa and ν = 0.35, including transverse normal and shear stresses. Multiply reported N/MPa values by the assumed base E in MPa for a linear force estimate in N.

The left and right grip faces have prescribed axial displacement constant through the thickness. Reference extension is 0.1% of the length. At the midplane, restrain z displacement along both grip ends and fix y at the lowest y node of each end. Top and bottom surfaces are traction free. These restraints differ from the single transverse anchor in the 2D calculation. Differences reflect both model and grip choices. The gauge uses thickness-averaged in-plane displacements and the original area-weighted central 60% fit.

Compare a 0.45 mm triangle mesh and quadratic depth expansion against 0.30 mm and cubic depth expansion. An earlier 0.95 to 0.70 mm comparison gave Δν = 0.01944 on the demo but further refinement shifted ν again. Use the finer pair for extension. Require mesh changes within 0.02 in ν and 5% in stiffness. Verify mesh volume against footprint area times depth. Reject relative axial imbalance, free residual or integrated work mismatch above 1e−6. A single polynomial across the depth may underresolve thick parts, layers or local surface effects.

### Compression eigenproblem

Reverse the reference extension stress for proportional shortening. With K the elastic stiffness and G assembled from the tensile reference stress, the compression tangent is K − λG. Each displacement component contributes its gradient on either side of the stress tensor in G. Solve Gv = μKv for the largest positive μ in each midplane symmetry class using homogeneous grip constraints. The critical multiplier is 1/μ. Reject relative eigen residuals above 1e−6. Multiply the positive reference strain and force magnitudes by this multiplier.

The symmetric class has even x and y displacements and odd z displacement through depth. The antisymmetric class reverses these parities and allows out-of-plane bending. The lower multiplier governs the ideal first mode. The preview samples the top surface at triangle vertices and scales the largest sampled displacement vector to unit length. Sign and amplitude are arbitrary.

For buckling, compare 0.70 mm with quadratic depth interpolation and 0.45 mm with cubic depth interpolation. Require the same first symmetry class and at most 5% change in both first force and strain. This separate screen does not certify the tensile gauge, track individual branches within a symmetry class or establish convergence of local stresses. Tests compare both weak-axis orientations of a 24 × 2 × 0.5 mm slender rectangular column at ν = 0 with the fixed-end Euler strain π² times the squared smaller cross-section dimension divided by 3L². Both agreed within 2%.

### Three example designs

[Results on both meshes](solid-buckling.csv) for 3 mm depth. The extension column uses the fine solid mesh. Compression values use the fine buckling mesh.

| Design | 3D ν | Sheet E / base E | First symmetry | Linear critical strain magnitude |
|---|---:|---:|---|---:|
| Re-entrant demo | −0.49915 | 0.21093 | Symmetric | 2.605% |
| Squares | −0.51401 | 0.10056 | Antisymmetric | 5.003% |
| Hubs | −0.50662 | 0.06670 | Symmetric | 15.963% |

All six mesh comparisons met their respective criteria. The hub result extrapolates far outside the small-strain regime. Treat these eigenvalues as idealized screening quantities only. The model does not update the geometry before instability and excludes imperfections, contact, yielding, fracture and post-buckling. Physical specimens may respond differently. No allowable or failure load is established.

[Demo first-mode preview](buckling-mode.png) shows the projected top surface with arbitrary deformation amplitude. Teal indicates lower modal displacement magnitude and orange indicates higher magnitude.
