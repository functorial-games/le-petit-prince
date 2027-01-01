# Frontal sheet v3 candidate

The seven v2 patch footprints overlap, so separate copies of their faces
cannot meet along common edges as drawn. On either side, the projected
mouth/modiolus overlap is approximately 0.01168 square cage units. The
nasolabial strip also overlaps the mouth band and the modiolus patch.

The v3 candidate preserves both v2 eye bands, the original inner lip loop
and both modiolus center points. It narrows the outer lip-band interface,
scales each filled pole patch to one quarter of its original radius and
keeps the first nine stations of each nasolabial strip. The seven local
patches remain distinct named face groups in one mesh. The connector
occupies the forehead, cheek, jaw and other space between them, using
triangles against the local quads. All anatomical and control candidates
in v0 through v2 are still available in their original files.

The right-half connector uses explicit segments on the feature rims and a
mesh of the intervals between them. It shares vertex IDs at those rims. Its
left half is the mirror image with repaired face winding. The center
line is shared and the mouth band's outer half-loop provides the seam
between the upper and lower center-line segments. The external rim is
a chosen cut through the frontal cage chart. The four named boundary
cycles therefore comprise three apertures and one exterior.

## Geometry verification

- 880 vertices, 184 quads and 1,308 fixed triangles.
- One connected genus-zero surface. Both triangulations have zero inverted
  faces and zero nonmanifold edges. Every interior vertex link closes and
  every boundary vertex link is a single path.
- The two 24-edge eyelid loops and the 20-edge lip loop retain their v2
  positions. Each mouth corner remains an eight-triangle filled fan about
  the original pole. The external perimeter has 20 edges.
- No feature zone increases its worst quad-area change from selecting the
  opposite diagonal. The highest value is 0.181% at the eye bands. The
  transition's triangles have a minimum angle of 11.48°.
- With repeated midpoint resampling on the existing cage chart, total area
  changes by 0.490%, 0.111% and 0.023% between successive levels from 1× to
  8×. Refinement holds the projected polygon boundaries fixed.

The [named boundary loops](frontal-sheet-v3-boundaries.tsv) and
[zone references](frontal-sheet-v3-zones.tsv) describe the surface data
available to a future volume boundary. A possible correspondence is from
each surface face to a matching oriented boundary facet, carrying zone and
vertex or interpolation identity. A particular volume discretization and a
verified correspondence are still open. The symmetrical cage and heuristic
depth chart support topology comparison. The drawings leave depth uncertain,
and no device, contact, actuator, or likeness verification is claimed.

## Reproduction

Generate the three OBJ variants, metric ledger, boundary ledger and preview
with `python3 pilot-wireframe/generate_frontal_sheet.py`. The committed
transition TSV stores the right-half connector recipe so regular regeneration
and CI use only the Python standard library. The optional
`--design-transition` mode re-authors that recipe using Triangle 20250106
and NumPy against the explicitly declared segment layout. Review and rerun
all checks if a control-zone boundary changes. The repository's
`python3 pilot-wireframe/check_geometry.py` also checks the original v0,
v1 and v2 files.
