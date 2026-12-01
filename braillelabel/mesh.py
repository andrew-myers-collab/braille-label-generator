"""Binary STL writer. One closed shell for the plate and one per dot.

A dot is a spherical cap on a short skirt. Each shell is convex, so each triangle is
turned to face away from the shell centroid. That gives outward normals.
"""

import math
import struct

SEGMENTS = 16        # vertices around each ring
RINGS = 4            # rings from the apex down to the plate top
SKIRT = 0.05         # mm of cylinder below the plate top
HEADER = b"braillelabel".ljust(80, b"\0")


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _normal(tri):
    n = _cross(_sub(tri[1], tri[0]), _sub(tri[2], tri[0]))
    length = math.sqrt(_dot(n, n))
    return (0.0, 0.0, 0.0) if length == 0 else (n[0] / length, n[1] / length, n[2] / length)


def _outward(verts, faces):
    """Turn index faces into coordinate triangles that face away from the centroid."""
    cx = sum(v[0] for v in verts) / len(verts)
    cy = sum(v[1] for v in verts) / len(verts)
    cz = sum(v[2] for v in verts) / len(verts)
    tris = []
    for a, b, c in faces:
        tri = (verts[a], verts[b], verts[c])
        mid = tuple(sum(v[i] for v in tri) / 3 - (cx, cy, cz)[i] for i in range(3))
        if _dot(_normal(tri), mid) < 0:
            tri = (tri[0], tri[2], tri[1])
        tris.append(tri)
    return tris


def plate_shell(width, height, thickness):
    """Return the 12 triangles of the plate box."""
    verts = [(x, y, z) for z in (0.0, thickness) for y in (0.0, height) for x in (0.0, width)]
    quads = [(0, 1, 3, 2), (4, 5, 7, 6), (0, 1, 5, 4), (2, 3, 7, 6), (0, 2, 6, 4), (1, 3, 7, 5)]
    faces = []
    for a, b, c, d in quads:
        faces += [(a, b, c), (a, c, d)]
    return _outward(verts, faces)


def cap_radius(base, height):
    """Radius of the sphere that has a cap of this base diameter and height."""
    r = base / 2
    return (r * r + height * height) / (2 * height)


def dot_shell(cx, cy, base, height, top):
    """Return the triangles of one dot. top is the z of the plate top."""
    r = base / 2
    big_r = cap_radius(base, height)
    zc = top + height - big_r                       # sphere center
    theta_max = math.asin(min(1.0, r / big_r))
    verts = [(cx, cy, top + height)]                # apex = index 0
    for i in range(1, RINGS + 1):
        theta = theta_max * i / RINGS
        radius, z = big_r * math.sin(theta), zc + big_r * math.cos(theta)
        if i == RINGS:                              # last ring sits exactly on the plate top
            radius, z = r, top
        for j in range(SEGMENTS):
            a = 2 * math.pi * j / SEGMENTS
            verts.append((cx + radius * math.cos(a), cy + radius * math.sin(a), z))
    skirt_start = len(verts)
    for j in range(SEGMENTS):
        a = 2 * math.pi * j / SEGMENTS
        verts.append((cx + r * math.cos(a), cy + r * math.sin(a), top - SKIRT))
    center = len(verts)
    verts.append((cx, cy, top - SKIRT))

    def ring(i):                                    # i = 1..RINGS; the skirt is RINGS + 1
        start = 1 + (i - 1) * SEGMENTS if i <= RINGS else skirt_start
        return [start + j for j in range(SEGMENTS)]

    faces = []
    first = ring(1)
    for j in range(SEGMENTS):
        faces.append((0, first[j], first[(j + 1) % SEGMENTS]))
    for i in range(1, RINGS + 1):                   # bands, and the skirt as the last band
        upper, lower = ring(i), ring(i + 1)
        for j in range(SEGMENTS):
            k = (j + 1) % SEGMENTS
            faces += [(upper[j], lower[j], lower[k]), (upper[j], lower[k], upper[k])]
    bottom = ring(RINGS + 1)
    for j in range(SEGMENTS):
        faces.append((center, bottom[j], bottom[(j + 1) % SEGMENTS]))
    return _outward(verts, faces)


def triangles_per_dot():
    return SEGMENTS + 2 * SEGMENTS * RINGS + SEGMENTS


def build_triangles(layout):
    p = layout.params
    tris = plate_shell(layout.width, layout.height, layout.thickness)
    for x, y_top in layout.dots:
        tris += dot_shell(x, layout.height - y_top, p.base, p.height, layout.thickness)
    return tris


def stl_bytes(triangles):
    out = [HEADER, struct.pack("<I", len(triangles))]
    for tri in triangles:
        out.append(struct.pack("<3f", *_normal(tri)))
        for v in tri:
            out.append(struct.pack("<3f", *v))
        out.append(b"\0\0")
    return b"".join(out)


def write_stl(layout, path):
    with open(path, "wb") as f:
        f.write(stl_bytes(build_triangles(layout)))
