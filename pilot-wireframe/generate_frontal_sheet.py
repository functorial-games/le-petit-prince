#!/usr/bin/env python3
"""Generate and verify the symmetric v3 frontal control-surface candidate."""

from __future__ import annotations

import argparse
from collections import defaultdict
from math import cos, isclose, radians, sin
from pathlib import Path
from xml.etree import ElementTree

from generate_control_cage import front_z
from generate_feature_topology import (
    annulus, area, build as build_local_patches, metrics, min_angle, tri_from_quad,
)


HERE = Path(__file__).resolve().parent
TRANSITION = HERE / "frontal-sheet-v3-transition.tsv"
# The right-half perimeter runs from the chin to the forehead. All coordinates
# are unitless, lie inside the existing cage, and keep its broader cheek region.
PERIMETER = (
    (0., -1.02), (.32, -.99), (.60, -.90), (.71, -.72), (.76, -.50),
    (.81, -.27), (.78, 0.), (.69, .24), (.64, .52), (.43, .75), (0., .82),
)
UPPER_SEAM = ((0., .65), (0., .48), (0., .36), (0., .20), (0., .04), (0., -.16))
LOWER_SEAM = ((0., -.75), (0., -.91))
EYE_PATCHES = ("eye_L", "eye_R")
HOLE_PATCHES = (*EYE_PATCHES, "mouth")
RIGHT_PATCHES = ("eye_R", "modiolus_R", "nasolabial_R")
BRIDGE_ZONE = "cheek_transition"


def edges(face):
    return zip(face, face[1:] + face[:1])


def edge_id(a, b):
    return (min(a, b), max(a, b))


def signed_double_area(vertices, face):
    return sum(vertices[a][0] * vertices[b][1] - vertices[b][0] * vertices[a][1]
               for a, b in edges(face))


def edge_uses(faces):
    uses = defaultdict(list)
    for face in faces:
        for a, b in edges(face):
            uses[edge_id(a, b)].append((a, b))
    return uses


def boundary_cycles(uses):
    sides = [usages[0] for usages in uses.values() if len(usages) == 1]
    successors = dict(sides)
    assert len(successors) == len(sides), "branched boundary"
    result = []
    while successors:
        start = next(iter(successors))
        loop = [start]
        vertex = successors.pop(start)
        while vertex != start:
            loop.append(vertex)
            vertex = successors.pop(vertex)
        result.append(tuple(loop))
    return result


def as_edge_set(loop):
    return {edge_id(a, b) for a, b in edges(loop)}


def v3_patches():
    patches = dict(build_local_patches())
    patches["mouth"] = annulus(0, -.48, ((.25, .05), (.277, .08), (.305, .14)), 20)
    for side in ("L", "R"):
        modiolus = patches["modiolus_" + side]
        cx, cy, _ = modiolus["vertices"][0]
        vertices = []
        for x, y, _ in modiolus["vertices"]:
            x, y = cx + (x - cx) / 4, cy + (y - cy) / 4
            vertices.append((x, y, front_z(y, x) + .012))
        modiolus["vertices"] = vertices

        nasolabial = patches["nasolabial_" + side]
        stations = len(nasolabial["vertices"]) // 3
        keep = [i for i in range(3 * stations) if i % stations < 9]
        remap = {old: new for new, old in enumerate(keep)}
        nasolabial["vertices"] = [nasolabial["vertices"][i] for i in keep]
        nasolabial["quads"] = [
            tuple(remap[i] for i in face)
            for face in nasolabial["quads"] if all(i in remap for i in face)
        ]
    return patches


def base_geometry():
    vertices = []
    faces = []
    interfaces = {}
    apertures = {}
    ranges = {}
    patches = v3_patches()
    for name, patch in patches.items():
        start = len(vertices)
        vertices.extend((0. if abs(x) < 1e-14 else x, y, z)
                        for x, y, z in patch["vertices"])
        ranges[name] = range(start, len(vertices))
        group = [tuple(start + i for i in face)
                 for face in patch["quads"] + patch["triangles"]]
        faces.extend((name, face) for face in group)
        loops = boundary_cycles(edge_uses(group))
        interfaces[name] = max(loops, key=lambda loop: abs(signed_double_area(vertices, loop)))
        if name in HOLE_PATCHES:
            assert len(loops) == 2
            apertures[name] = next(loop for loop in loops if loop != interfaces[name])

    def add_projection(points):
        start = len(vertices)
        for x, y in points:
            vertices.append((x, y, front_z(y, x)))
        return list(range(start, len(vertices)))

    mouth = ranges["mouth"]
    eye_and_cheek_holes = [interfaces[name] for name in RIGHT_PATCHES]
    # Upper-center to lower-center along the positive-x outer mouth arc.
    mouth_arc = [mouth[i] for i in (45, 44, 43, 42, 41, 40, 59, 58, 57, 56, 55)]
    assert all(vertices[i][0] >= 0. for i in mouth_arc)
    assert {edge_id(a, b) for a, b in zip(mouth_arc, mouth_arc[1:])} <= as_edge_set(
        interfaces["mouth"]
    )
    rim = add_projection(PERIMETER)
    outer = [rim[-1], *add_projection(UPPER_SEAM), *mouth_arc,
             *add_projection(LOWER_SEAM), *rim[:-1]]
    poles = {name: ranges[name][0] for name in ("modiolus_L", "modiolus_R")}
    return vertices, faces, apertures, rim, outer, eye_and_cheek_holes, poles


def design_transition(path):
    """Re-author the bridge with Triangle. Routine regeneration uses its TSV."""
    from numpy import array
    import triangle

    vertices, _, _, _, outer, holes, _ = base_geometry()
    segments = sorted(set(edge_id(a, b) for loop in [outer, *holes] for a, b in edges(loop)))
    existing = sorted({i for segment in segments for i in segment})
    local = {i: index for index, i in enumerate(existing)}
    # All seeds are strictly inside the holes made in the right-half connector.
    # The eye seed is the aperture center; the original annulus fills its band.
    seeds = ((.32, .20), (.34, -.47), (.199, -.25))
    xy = array([vertices[i][:2] for i in existing])
    plan = triangle.triangulate({
        "vertices": xy, "holes": array(seeds),
        "segments": array([(local[a], local[b]) for a, b in segments]),
    }, "pYq30a0.002Q")
    assert (plan["vertices"][:len(existing)] == xy).all()
    created = plan["vertices"][len(existing):]
    remap = existing + list(range(len(vertices), len(vertices) + len(created)))
    rows = ["kind\tindex_or_a\tx_or_b\ty_or_c"]
    rows.extend(f"point\t{index}\t{x:.17g}\t{y:.17g}"
                for index, (x, y) in zip(remap[len(existing):], created))
    facets = []
    for triangle in plan["triangles"]:
        face = tuple(remap[index] for index in triangle)
        start = face.index(min(face))
        facets.append(face[start:] + face[:start])
    rows.extend(f"triangle\t{a}\t{b}\t{c}" for a, b, c in sorted(facets))
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")


def build():
    vertices, faces, apertures, right_rim, _, _, poles = base_geometry()
    transitions = []
    for row in TRANSITION.read_text(encoding="utf-8").splitlines()[1:]:
        kind, a, b, c = row.split("\t")
        if kind == "point":
            x, y = float(b), float(c)
            assert int(a) == len(vertices) and x > 0.
            vertices.append((x, y, front_z(y, x)))
        elif kind == "triangle":
            transitions.append((int(a), int(b), int(c)))
        else:
            raise ValueError(f"Unknown transition row {kind}")
    lookup = {(round(x, 13), round(y, 13)): i for i, (x, y, _) in enumerate(vertices)}
    mirrored = {}
    for index in sorted({i for face in transitions for i in face} | set(right_rim)):
        x, y, z = vertices[index]
        key = (round(-x, 13), round(y, 13))
        if key not in lookup:
            lookup[key] = len(vertices)
            vertices.append((-x, y, z))
        mirrored[index] = lookup[key]
    faces.extend((BRIDGE_ZONE, face) for face in transitions)
    faces.extend((BRIDGE_ZONE, tuple(mirrored[i] for i in reversed(face)))
                 for face in transitions)
    rim = tuple(right_rim + [mirrored[i] for i in right_rim[-2:0:-1]])
    return vertices, faces, apertures, rim, poles


def triangulate(face, mode):
    if len(face) == 3:
        return (face,)
    return tri_from_quad(face, mode)


def check_topology(vertices, faces, apertures, rim, poles):
    uses = edge_uses(face for _, face in faces)
    assert all(len(value) in (1, 2) for value in uses.values()), "nonmanifold edge"
    assert all(len(value) == 1 or value[0] == value[1][::-1] for value in uses.values())
    cycles = boundary_cycles(uses)
    expected = {"perimeter": rim, **apertures}
    assert len(cycles) == len(expected)
    assert all(as_edge_set(loop) in [as_edge_set(actual) for actual in cycles]
               for loop in expected.values())
    adjacent = defaultdict(set)
    links = defaultdict(lambda: defaultdict(set))
    for _, face in faces:
        for i, cur in enumerate(face):
            prev, nxt = face[i - 1], face[(i + 1) % len(face)]
            adjacent[cur].update((prev, nxt))
            links[cur][prev].add(nxt)
            links[cur][nxt].add(prev)
        for mode in ("A", "B"):
            for triangle in triangulate(face, mode):
                assert signed_double_area(vertices, triangle) > 1e-12, (mode, triangle)
    assert reachable(adjacent, 0) == set(range(len(vertices))), "sheet disconnected"
    assert len(vertices) - len(uses) + len(faces) == -2
    for vertex, link in links.items():
        assert reachable(link, next(iter(link))) == set(link), ("split vertex fan", vertex)
        ends = sum(len(neighbors) == 1 for neighbors in link.values())
        assert ends in (0, 2) and all(len(n) in (1, 2) for n in link.values())
    for zone, pole in poles.items():
        fans = [(name, face) for name, face in faces if pole in face]
        assert len(fans) == 8 and all(name == zone and len(face) == 3 for name, face in fans)
        assert all(pole not in loop for loop in expected.values())

    projected = sum(signed_double_area(vertices, face) for _, face in faces)
    expected_projected = abs(signed_double_area(vertices, rim)) - sum(
        abs(signed_double_area(vertices, loop)) for loop in apertures.values()
    )
    assert abs(projected - expected_projected) < 1e-10
    reflection = {(round(x, 12), round(y, 12), round(z, 12)): i
                  for i, (x, y, z) in enumerate(vertices)}
    assert len(reflection) == len(vertices), "coincident vertices"
    mirrored = {i: reflection[-x, y, z] for (x, y, z), i in reflection.items()}
    face_indices = {frozenset(face) for _, face in faces}
    assert len(face_indices) == len(faces), "duplicated face"
    assert all(frozenset(mirrored[i] for i in face) in face_indices for _, face in faces)
    return expected


def reachable(graph, start):
    found = {start}
    stack = [start]
    while stack:
        for neighbor in graph[stack.pop()] - found:
            found.add(neighbor)
            stack.append(neighbor)
    return found


def refine(vertices, faces):
    """Split all faces and resample the cage chart at shared edge midpoints."""
    vertices = list(vertices)
    new_faces = []
    midpoints = {}

    def add_mean(indices):
        points = [vertices[i] for i in indices]
        count = len(points)
        x = sum(p[0] for p in points) / count
        y = sum(p[1] for p in points) / count
        lift = sum(p[2] - front_z(p[1], p[0]) for p in points) / count
        i = len(vertices)
        vertices.append((x, y, front_z(y, x) + lift))
        return i

    for name, face in faces:
        mids = []
        for a, b in edges(face):
            key = edge_id(a, b)
            if key not in midpoints:
                midpoints[key] = add_mean(key)
            mids.append(midpoints[key])
        if len(face) == 3:
            a, b, c = face
            ab, bc, ca = mids
            split = ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca))
        else:
            center = add_mean(face)
            split = tuple((i, mids[j], center, mids[j - 1]) for j, i in enumerate(face))
        new_faces.extend((name, piece) for piece in split)
    return vertices, new_faces


def measurements(vertices, faces, quality=True):
    area_a = defaultdict(float)
    area_b = defaultdict(float)
    worst = defaultdict(float)
    min_angles = defaultdict(lambda: 180.)
    for name, face in faces:
        facets_a = [[vertices[i] for i in tri] for tri in triangulate(face, "A")]
        facets_b = [[vertices[i] for i in tri] for tri in triangulate(face, "B")]
        a = sum(area(*triangle) for triangle in facets_a)
        b = sum(area(*triangle) for triangle in facets_b)
        area_a[name] += a
        area_b[name] += b
        if quality:
            worst[name] = max(worst[name], abs(a - b) / max(a, b))
            min_angles[name] = min(min_angles[name], *(min_angle(*tri) for tri in facets_a + facets_b))
    return area_a, area_b, worst, min_angles


def generate():
    vertices, faces, apertures, rim, poles = build()
    boundaries = check_topology(vertices, faces, apertures, rim, poles)
    _, _, worst, min_angles = measurements(vertices, faces)
    assert min(min_angles.values()) > 9., min_angles
    rows = ["zone\tmetric\tvalue"]
    for name, patch in build_local_patches():
        if name in apertures:
            source_vertices = patch["vertices"]
            source_cycles = boundary_cycles(edge_uses(patch["quads"] + patch["triangles"]))
            source_inner = min(
                source_cycles, key=lambda loop: abs(signed_double_area(source_vertices, loop))
            )
            source_points = {tuple(round(value, 12) for value in source_vertices[i])
                             for i in source_inner}
            aperture_points = {tuple(round(value, 12) for value in vertices[i])
                               for i in apertures[name]}
            assert aperture_points == source_points, ("moved aperture", name)
        if name in poles:
            assert vertices[poles[name]] == patch["vertices"][0], ("moved pole", name)
        prior = metrics(patch)[1]
        assert worst[name] <= prior + 1e-12
        rows.append(f"{name}\tv2_worst_quad_diagonal\t{prior:.9g}")
        rows.append(f"{name}\tv3_worst_quad_diagonal\t{worst[name]:.9g}")
    rows.extend(f"{name}\tmin_triangle_angle_deg\t{angle:.6g}"
                for name, angle in sorted(min_angles.items()))
    rows.extend(f"{name}\tboundary_edges\t{len(loop)}"
                for name, loop in boundaries.items())
    rows.append(f"sheet\tvertices\t{len(vertices)}")
    rows.append(f"sheet\tquads\t{sum(len(face) == 4 for _, face in faces)}")
    rows.append(f"sheet\tfixed_triangles\t{sum(len(face) == 3 for _, face in faces)}")
    rows.extend(("sheet\tcomponents\t1", "sheet\tnonmanifold_edges\t0",
                 "sheet\tinverted_facets\t0", "sheet\tgenus\t0"))

    local_v, local_f = vertices, faces
    previous = None
    changes = []
    for factor in (1, 2, 4, 8):
        if factor > 1:
            local_v, local_f = refine(local_v, local_f)
        first, second, _, _ = measurements(local_v, local_f, quality=False)
        totals = {name: (first[name] + second[name]) / 2 for name in first}
        totals["sheet"] = sum(totals.values())
        for name, value in totals.items():
            rows.append(f"{name}\trefine_{factor}_area\t{value:.9f}")
            if previous:
                change = abs(value - previous[name]) / value
                rows.append(f"{name}\trefine_{factor}_relative_change\t{change:.9g}")
                if name == "sheet":
                    changes.append(change)
        previous = totals
    assert changes[2] < changes[1] < changes[0] and changes[-1] < .001, changes

    artifacts = {f"pilot-frontal-sheet-v3-{suffix}.obj": obj(vertices, faces, mode)
                 for suffix, mode in (("quads", None), ("tri-A", "A"), ("tri-B", "B"))}
    artifacts["frontal-sheet-v3-metrics.tsv"] = "\n".join(rows) + "\n"
    artifacts["pilot-frontal-sheet-v3.svg"] = svg(vertices, faces, boundaries)
    artifacts["frontal-sheet-v3-boundaries.tsv"] = "boundary\tobj_vertex_ids\n" + "".join(
        f"{name}\t{' '.join(str(i + 1) for i in loop)}\n" for name, loop in boundaries.items()
    )
    return artifacts


def obj(vertices, faces, mode):
    lines = ["# Pilot connected frontal control-surface candidate; unitless, +Z forward."]
    lines.extend(f"v {x:.9f} {y:.9f} {z:.9f}" for x, y, z in vertices)
    group = None
    for name, face in faces:
        if name != group:
            lines.append("g " + name)
            group = name
        for facet in triangulate(face, mode) if mode else (face,):
            lines.append("f " + " ".join(str(i + 1) for i in facet))
    return "\n".join(lines) + "\n"


def svg(vertices, faces, boundaries):
    from xml.sax.saxutils import escape

    rows = ['<svg xmlns="http://www.w3.org/2000/svg" width="1240" height="580" viewBox="0 0 1240 580">',
            '<rect width="1240" height="580" fill="#11161a"/>',
            '<g font-family="monospace" fill="#e8dfc6">',
            '<text x="24" y="32" font-size="20">Pilot v3 frontal control surface</text>',
            '<text x="24" y="557" fill="#81c1d2">Eye and mouth aperture edges</text>',
            '<text x="370" y="557">Front sheet perimeter</text></g>']
    mesh_edges = sorted(edge_uses(face for _, face in faces))
    for name, yaw, center in (("Front", 0, 224), ("Three-quarter", 40, 640), ("Profile", 90, 1050)):
        angle = radians(yaw)
        xy = [(center + 204 * (x * cos(angle) + (z - .75) * sin(angle)), 273 - 204 * y)
              for x, y, z in vertices]
        points = [f"{x:.1f} {y:.1f}" for x, y in xy]
        path = "".join(f"M{points[a]}L{points[b]}" for a, b in mesh_edges)
        rows.append(f'<g id="{name.lower()}"><text x="{center}" y="525" fill="#e8dfc6" '
                    f'font-family="monospace" text-anchor="middle">{name}</text>')
        rows.append(f'<path d="{path}" stroke="#766b5f" stroke-width=".55" fill="none"/>')
        for boundary, loop in boundaries.items():
            color = "#e8dfc6" if boundary == "perimeter" else "#81c1d2"
            path = "M" + "L".join(points[i] for i in loop) + "Z"
            rows.append(f'<path d="{path}" stroke="{color}" stroke-width="1.4" fill="none">'
                        f'<title>{escape(boundary)}</title></path>')
        rows.append("</g>")
    rows.append("</svg>")
    return "\n".join(rows) + "\n"


def obj_records(content):
    vertices, groups_and_faces = [], []
    for line in content.splitlines():
        kind, _, record = line.partition(" ")
        if kind == "v":
            vertices.append(tuple(float(value) for value in record.split()))
        elif kind in ("g", "f"):
            groups_and_faces.append(line.split())
    return vertices, groups_and_faces


def equivalent_output(name, actual, expected):
    if name.endswith(".obj"):
        actual_vertices, actual_faces = obj_records(actual)
        expected_vertices, expected_faces = obj_records(expected)
        return (actual_faces == expected_faces and len(actual_vertices) == len(expected_vertices)
                and all(len(a) == 3 and all(isclose(x, y, abs_tol=2e-8) for x, y in zip(a, b))
                        for a, b in zip(actual_vertices, expected_vertices)))
    if name.endswith("-metrics.tsv"):
        def table(content):
            return {tuple(row[:-1]): float(row[-1])
                    for row in (line.split("\t") for line in content.splitlines()[1:])}
        a, b = table(actual), table(expected)
        return a.keys() == b.keys() and all(isclose(a[k], b[k], abs_tol=1e-9) for k in a)
    if name.endswith(".svg"):
        def view_labels(content):
            svg = ElementTree.fromstring(content)
            return [group.attrib["id"] for group in svg if "id" in group.attrib]
        return view_labels(actual) == view_labels(expected)
    return actual == expected


def main():
    args = argparse.ArgumentParser(description=__doc__)
    mode = args.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--design-transition", action="store_true")
    options = args.parse_args()
    if options.design_transition:
        design_transition(TRANSITION)
    files = generate()
    if options.check:
        stale = [name for name, content in files.items()
                 if not (HERE / name).is_file() or not equivalent_output(name, (HERE / name).read_text(encoding="utf-8"), content)]
        if stale:
            args.exit(1, f"frontal-sheet-v3 output drift: {', '.join(stale)}\n")
    else:
        for name, content in files.items():
            (HERE / name).write_text(content, encoding="utf-8")
    print("pilot frontal sheet v3: topology, winding, symmetry, diagonals and refinement pass")


if __name__ == "__main__":
    main()
