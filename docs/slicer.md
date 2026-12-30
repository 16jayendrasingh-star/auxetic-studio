# Seed 7 toolpath inspection

**The demo passed the continuous-wall and open-cell check for this profile.** PrusaSlicer 2.7.2 sliced the 3 mm STL flat into 15 layers. Visual review of the first, middle and last layers showed perimeter lines following the vertical posts and angled ribs with gap fill between them. Each layer retained all 13 distinct openings and a connected extrusion footprint covering every nominal rib centerline.

![Extrusions on layers 1, 8 and 15](slicer.png)

The [layer table](slicer.csv) gives the minimum opening area retained relative to the nominal opening, and the fraction of nominal solid area covered. Across the 15 layers, the minima were 99.981% and 99.705%, respectively. The footprint also contained 16–27 small enclosed gaps per layer. The largest was about 0.00295 mm². These are gaps in an approximate geometric reconstruction. Actual porosity, layer adhesion and mechanical response remain unknown.

## Repeat the inspection

Use the [clean seed 7 demo](release.md#reference-calculation) and PrusaSlicer 2.7.2. The [preview profile](demo-slicer.ini) specifies a 0.4 mm nozzle, 0.2 mm layers, classic perimeters, 0.45 mm perimeter width, 100% rectilinear fill and no skirt or brim. The slicer used variable-width gap fill between external perimeters. This profile is for inspection only. The G-code is temporary and has no printer-specific setup.

```bash
work=$(mktemp -d)
sha256sum runs/demo/sheet.stl
prusa-slicer --load docs/demo-slicer.ini --center 100,100 --export-gcode --output "$work/demo.gcode" runs/demo/sheet.stl
.venv/bin/python -m scripts.slicer_review "$work/demo.gcode" "$work"
cmp "$work/slicer.csv" docs/slicer.csv
```

Compare the checksum with the release guide and inspect the generated PNG. The [review script](../scripts/slicer_review.py) reads this specific slicer's absolute XY and relative E linear moves. It omits travel and retractions. For each layer it buffers positive extrusion segments by half the reported width with round ends, then unions them. The drawing shows centerlines with a common stroke width. The calculations use the reported widths.

The check requires one connected polygon covering the nominal rib centerlines and 13 distinct voids each overlapping at least 95% of its corresponding nominal opening. The 95% threshold is a project screening choice. The method does not model seam flow, cooling, shrinkage, overextrusion or actual bonding. Changes in slicer version, nozzle, profile or geometry need a new inspection.
