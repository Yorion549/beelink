"""BeeLink model on real OSM green polygons.

Pipeline: GeoJSON -> projected GeoDataFrame (UTM 43N) -> merged green clusters
-> distance graph (cluster-to-cluster) -> candidate bridge points -> greedy picks.

Score = share of GREEN AREA that sits in the largest connected group (0..100).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from pyproj import Transformer
from shapely import STRtree
from shapely.geometry import Point, shape
from shapely.ops import nearest_points, unary_union

ROOT = Path(__file__).resolve().parents[1]
GREEN_PATH = ROOT / "data" / "almaty_green.geojson"

CRS_M = "EPSG:32643"  # UTM zone 43N, meters
_to_m = Transformer.from_crs("EPSG:4326", CRS_M, always_xy=True)
_to_ll = Transformer.from_crs(CRS_M, "EPSG:4326", always_xy=True)

MERGE_GAP_M = 25.0
MIN_CLUSTER_M2 = 10000.0  # 1 ha: a "green zone" for the graph
HEAT_CELL_M = 250.0


def to_ll(x: float, y: float) -> tuple[float, float]:
    lon, lat = _to_ll.transform(x, y)
    return lat, lon


def to_m(lat: float, lon: float) -> tuple[float, float]:
    return _to_m.transform(lon, lat)


def _project(geom):
    from shapely.ops import transform

    return transform(lambda x, y, z=None: _to_m.transform(x, y), geom)


@dataclass
class GreenData:
    polys_m: list  # projected polygons (raw OSM green)
    clusters: list  # merged clusters: dict(id, geom, area, lat, lon)
    heat: list  # [lat, lon, weight]


def load_green(path: Path = GREEN_PATH) -> GreenData:
    gj = json.loads(path.read_text(encoding="utf-8"))
    polys = [_project(shape(f["geometry"])) for f in gj["features"]]
    polys = [p for p in polys if not p.is_empty]

    merged = unary_union([p.buffer(MERGE_GAP_M / 2) for p in polys])
    parts = list(merged.geoms) if hasattr(merged, "geoms") else [merged]
    tree = STRtree(polys)
    clusters = []
    for i, part in enumerate(parts):
        # real green inside this merged blob (undo the buffer for area)
        idx = tree.query(part)
        inside = unary_union([polys[j] for j in idx if polys[j].intersects(part)])
        area = inside.area
        if area < MIN_CLUSTER_M2:
            continue
        c = inside.representative_point()
        lat, lon = to_ll(c.x, c.y)
        clusters.append({"id": f"g{i}", "geom": inside, "area": area, "lat": lat, "lon": lon})
    clusters.sort(key=lambda c: -c["area"])

    return GreenData(polys_m=polys, clusters=clusters, heat=_density(polys))


def _density(polys: list) -> list:
    """Green share per grid cell -> [lat, lon, weight] (point-sampling raster)."""
    import shapely

    allg = unary_union(polys)
    shapely.prepare(allg)
    minx, miny, maxx, maxy = allg.bounds
    sub = 50.0  # sample step, m
    per = int(HEAT_CELL_M // sub)  # samples per cell side
    nx = int((maxx - minx) // sub) // per * per
    ny = int((maxy - miny) // sub) // per * per
    xs = minx + (np.arange(nx) + 0.5) * sub
    ys = miny + (np.arange(ny) + 0.5) * sub
    gx, gy = np.meshgrid(xs, ys)
    inside = shapely.contains_xy(allg, gx.ravel(), gy.ravel()).reshape(ny, nx)
    share = inside.reshape(ny // per, per, nx // per, per).mean(axis=(1, 3))
    out = []
    cell = per * sub
    for iy, ix in zip(*np.nonzero(share >= 0.04)):
        cx = minx + (ix + 0.5) * cell
        cy = miny + (iy + 0.5) * cell
        lat, lon = to_ll(cx, cy)
        out.append([round(lat, 5), round(lon, 5), round(float(share[iy, ix]), 3)])
    return out

# ---------- graph ----------

class Model:
    """Cluster graph for a given flight threshold."""

    def __init__(self, data: GreenData, threshold_m: float):
        self.data = data
        self.t = float(threshold_m)
        cl = data.clusters
        self.n = len(cl)
        # each green zone counts equally: a huge mountain forest must not hide urban gaps
        self.areas = np.ones(len(cl))
        self.total = float(self.areas.sum())
        geoms = [c["geom"].simplify(6, preserve_topology=True) for c in cl]
        self.tree = STRtree(geoms)
        self.geoms = geoms
        self.base_edges = self._edges_within(self.t)
        self.candidates = self._candidates()

    def _edges_within(self, d: float):
        edges = []
        for i, g in enumerate(self.geoms):
            for j in self.tree.query(g, predicate="dwithin", distance=d):
                if j > i:
                    edges.append((i, int(j)))
        return edges

    def _candidates(self):
        """Midpoints between clusters whose gap is (t, 2t]: one flowerbed bridges them."""
        cands = []
        seen = set()
        for i, g in enumerate(self.geoms):
            for j in self.tree.query(g, predicate="dwithin", distance=2 * self.t):
                j = int(j)
                if j <= i or (i, j) in seen:
                    continue
                d = g.distance(self.geoms[j])
                if d <= self.t or d > 2 * self.t:
                    continue
                seen.add((i, j))
                p1, p2 = nearest_points(g, self.geoms[j])
                mx, my = (p1.x + p2.x) / 2, (p1.y + p2.y) / 2
                pt = Point(mx, my)
                touch = [int(k) for k in self.tree.query(pt, predicate="dwithin", distance=self.t)]
                lat, lon = to_ll(mx, my)
                cands.append({"x": mx, "y": my, "lat": lat, "lon": lon,
                              "touch": touch, "pair": (i, j), "gap": d})
        return cands

    # union-find over clusters
    def _components(self, extra_links: list[list[int]]):
        parent = list(range(self.n))

        def find(a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        def union(a, b):
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[ra] = rb

        for a, b in self.base_edges:
            union(a, b)
        for touch in extra_links:
            for k in touch[1:]:
                union(touch[0], k)
        return [find(i) for i in range(self.n)]

    def metrics(self, extra_links: list[list[int]]):
        if self.n == 0:
            return {"score": 0.0, "components": 0, "isolated": 0, "labels": []}
        labels = self._components(extra_links)
        area_by = {}
        for i, r in enumerate(labels):
            area_by[r] = area_by.get(r, 0.0) + self.areas[i]
        main = max(area_by, key=area_by.get)
        score = 100.0 * area_by[main] / self.total
        isolated = sum(1 for i, r in enumerate(labels) if r != main)
        return {"score": round(score, 1), "components": len(area_by),
                "isolated": isolated, "main": main, "labels": labels}

    def lines_for(self, lat: float, lon: float, touch: list[int], limit: int = 3):
        """Dashed bridge lines from a point to nearest edges of touched clusters."""
        pt = Point(*to_m(lat, lon))
        ranked = sorted(touch, key=lambda k: self.geoms[k].distance(pt))[:limit]
        out = []
        for k in ranked:
            _, q = nearest_points(pt, self.geoms[k])
            out.append(((lat, lon), to_ll(q.x, q.y)))
        return out

    def greedy(self, k: int):
        """Pick k bridge points maximizing score gain (area-weighted)."""
        picked, links = [], []
        base_labels = self._components([])
        pool = [
            c for c in self.candidates
            if len({base_labels[t] for t in c["touch"]}) >= 2
        ]
        for _ in range(k):
            base = self.metrics(links)["score"]
            best, best_gain = None, 0.0
            for c in pool:
                if c in picked:
                    continue
                gain = self.metrics(links + [c["touch"]])["score"] - base
                if gain > best_gain:
                    best, best_gain = c, gain
            if best is None:
                break
            best = {**best, "gain": round(best_gain, 2)}
            picked.append(best)
            links.append(best["touch"])
        return picked

    def links_for(self, points: list[dict]) -> list[list[int]]:
        out = []
        for p in points:
            pt = Point(*to_m(p["lat"], p["lon"]))
            touch = [int(k) for k in self.tree.query(pt, predicate="dwithin", distance=self.t)]
            out.append(touch)
        return out



