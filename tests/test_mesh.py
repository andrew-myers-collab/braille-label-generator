import math
import struct
import unittest
from collections import Counter

from braillelabel import dims, mesh
from braillelabel.layout import build_layout

ADA = dims.PRESETS["ada-2010"]


def read_stl(data):
    """Return the triangles of a binary STL as tuples of three xyz tuples."""
    (count,) = struct.unpack_from("<I", data, 80)
    tris = []
    for i in range(count):
        values = struct.unpack_from("<12f", data, 84 + 50 * i)
        tris.append(tuple(tuple(values[3 + 3 * k: 6 + 3 * k]) for k in range(3)))
    return tris


def shells(tris):
    """Group triangles into connected shells through shared vertices."""
    parent = {}

    def find(v):
        while parent.setdefault(v, v) != v:
            parent[v] = parent[parent[v]]
            v = parent[v]
        return v

    for tri in tris:
        for v in tri[1:]:
            parent[find(v)] = find(tri[0])
    groups = {}
    for tri in tris:
        groups.setdefault(find(tri[0]), []).append(tri)
    return list(groups.values())


def volume(tris):
    return sum(sum(a[i] * (b[(i + 1) % 3] * c[(i + 2) % 3] - b[(i + 2) % 3] * c[(i + 1) % 3])
                   for i in range(3)) / 6 for a, b, c in tris)


class MeshTests(unittest.TestCase):
    def setUp(self):
        self.layout = build_layout("Room 101", ADA)
        self.data = mesh.stl_bytes(mesh.build_triangles(self.layout))
        self.tris = read_stl(self.data)

    def test_cap_radius_formula(self):
        r, h = ADA.base / 2, ADA.height
        big_r = mesh.cap_radius(ADA.base, h)
        self.assertAlmostEqual(big_r, (r * r + h * h) / (2 * h), places=12)
        tris = mesh.dot_shell(10.0, 20.0, ADA.base, h, 2.0)
        center = (10.0, 20.0, 2.0 + h - big_r)
        cap = {v for t in tris for v in t if v[2] >= 2.0 - 1e-9}
        for v in cap:
            self.assertAlmostEqual(math.dist(v, center), big_r, delta=1e-6)

    def test_cap_top_is_plate_top_plus_height(self):
        tris = mesh.dot_shell(10.0, 20.0, ADA.base, ADA.height, 2.0)
        top = max(v[2] for t in tris for v in t)
        self.assertAlmostEqual(top, 2.0 + ADA.height, delta=1e-6)

    def test_triangle_count_formula(self):
        n = len(self.layout.dots)
        self.assertEqual(mesh.triangles_per_dot(), 160)
        self.assertEqual(len(self.tris), 12 + 160 * n)

    def test_each_shell_is_watertight(self):
        groups = shells(self.tris)
        self.assertEqual(len(groups), 1 + len(self.layout.dots))
        for group in groups:
            edges = Counter()
            for a, b, c in group:
                for u, v in ((a, b), (b, c), (c, a)):
                    edges[frozenset((u, v))] += 1
            self.assertTrue(all(n == 2 for n in edges.values()))

    def test_shells_face_outward(self):
        for group in shells(self.tris):
            self.assertGreater(volume(group), 0)

    def test_stl_size_and_header(self):
        self.assertEqual(len(self.data), 84 + 50 * len(self.tris))
        self.assertTrue(self.data.startswith(b"braillelabel"))

    def test_bbox_is_plate_plus_dot_height(self):
        xs = [v[0] for t in self.tris for v in t]
        ys = [v[1] for t in self.tris for v in t]
        zs = [v[2] for t in self.tris for v in t]
        self.assertAlmostEqual(min(xs), 0.0, delta=1e-4)
        self.assertAlmostEqual(max(xs), self.layout.width, delta=1e-4)
        self.assertAlmostEqual(min(ys), 0.0, delta=1e-4)
        self.assertAlmostEqual(max(ys), self.layout.height, delta=1e-4)
        self.assertAlmostEqual(min(zs), 0.0, delta=1e-4)
        self.assertAlmostEqual(max(zs), ADA.thickness + ADA.height, delta=1e-4)

    def test_hemisphere_dot_builds(self):
        tris = mesh.dot_shell(0.0, 0.0, 1.0, 0.5, 2.0)    # height == base / 2
        self.assertEqual(len(tris), mesh.triangles_per_dot())


if __name__ == "__main__":
    unittest.main()
