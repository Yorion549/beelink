"""Fetch green areas of Almaty from OSM (Overpass) and cache as GeoJSON.

Run once:  python -m src.osm_fetch
Output:    data/almaty_green.geojson  (polygons, EPSG:4326)
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import requests
from shapely.geometry import LineString, MultiPolygon, Polygon, mapping
from shapely.ops import linemerge, polygonize, unary_union

ROOT = Path(__file__).resolve().parents[1]
OUT_PATH = ROOT / "data" / "almaty_green.geojson"

# south, west, north, east
BBOX = (43.15, 76.78, 43.38, 77.07)
TILES = 5  # split bbox into TILES x TILES requests (Overpass limits)

ENDPOINTS = [
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]

MIN_AREA_M2 = 400.0
SIMPLIFY_DEG = 0.00003  # ~3 m

_WAY_TAGS = [
    ("leisure", "park"), ("leisure", "garden"), ("leisure", "nature_reserve"),
    ("landuse", "grass"), ("landuse", "forest"), ("landuse", "meadow"),
    ("landuse", "orchard"), ("landuse", "village_green"), ("landuse", "recreation_ground"),
    ("natural", "wood"), ("natural", "scrub"), ("natural", "grassland"),
]
_REL_TAGS = [
    ("leisure", "park"), ("leisure", "garden"), ("leisure", "nature_reserve"),
    ("landuse", "forest"), ("landuse", "grass"), ("natural", "wood"),
]
QUERY = (
    "[out:json][timeout:90];(\n"
    + "".join(f'way["{k}"="{v}"]({{b}});\n' for k, v in _WAY_TAGS)
    + "".join(f'relation["{k}"="{v}"]({{b}});\n' for k, v in _REL_TAGS)
    + ");out geom;"
)


def _tiles():
    s, w, n, e = BBOX
    dlat, dlon = (n - s) / TILES, (e - w) / TILES
    for i in range(TILES):
        for j in range(TILES):
            yield (s + i * dlat, w + j * dlon, s + (i + 1) * dlat, w + (j + 1) * dlon)


def _post(query: str, attempts: int = 6) -> dict:
    last = None
    for attempt in range(attempts):
        url = ENDPOINTS[attempt % len(ENDPOINTS)]
        try:
            r = requests.post(
                url,
                data={"data": query},
                headers={
                    "User-Agent": "BeeLink-hackathon/0.1 (pollinator corridors Almaty)",
                    "Accept": "application/json",
                },
                timeout=100,
            )
            if r.status_code == 200:
                return r.json()
            last = f"{url} -> HTTP {r.status_code}"
        except Exception as exc:  # noqa: BLE001
            last = f"{url} -> {exc}"
        print("  retry:", last, flush=True)
        time.sleep(3 + attempt * 2)
    raise RuntimeError(f"Overpass failed: {last}")


def _way_geom(el: dict):
    pts = [(p["lon"], p["lat"]) for p in el.get("geometry", [])]
    if len(pts) < 4 or pts[0] != pts[-1]:
        return None
    poly = Polygon(pts)
    return poly if poly.is_valid else poly.buffer(0)


def _relation_geom(el: dict):
    outers, inners = [], []
    for m in el.get("members", []):
        if m.get("type") != "way" or "geometry" not in m:
            continue
        line = LineString([(p["lon"], p["lat"]) for p in m["geometry"]])
        if len(line.coords) < 2:
            continue
        (inners if m.get("role") == "inner" else outers).append(line)
    if not outers:
        return None
    outer = unary_union(list(polygonize(linemerge(outers))))
    if outer.is_empty:
        return None
    if inners:
        inner = unary_union(list(polygonize(linemerge(inners))))
        outer = outer.difference(inner)
    return outer if outer.is_valid else outer.buffer(0)


def _kind(tags: dict) -> str:
    if tags.get("leisure") in ("park", "garden", "nature_reserve", "playground"):
        return "park"
    if tags.get("landuse") in ("forest",) or tags.get("natural") in ("wood",):
        return "forest"
    if tags.get("landuse") in ("orchard", "vineyard"):
        return "orchard"
    return "grass"


def _fetch_bbox(s: float, w: float, n: float, e: float, depth: int = 0) -> list[dict]:
    """Fetch a bbox; on failure split into 4 sub-boxes (up to 2 levels)."""
    cache_dir = ROOT / "data" / "_osm_tiles"
    cache_dir.mkdir(parents=True, exist_ok=True)
    b = f"{s:.5f},{w:.5f},{n:.5f},{e:.5f}"
    cache = cache_dir / (b.replace(",", "_") + ".json")
    if cache.exists():
        print(f"  cached {b}", flush=True)
        return [json.loads(cache.read_text(encoding="utf-8"))]
    print(f"  fetch d{depth} {b}", flush=True)
    try:
        data = _post(QUERY.format(b=b), attempts=3 if depth < 2 else 8)
        cache.write_text(json.dumps(data), encoding="utf-8")
        time.sleep(1)
        return [data]
    except RuntimeError as exc:
        if depth >= 2:
            print(f"  GIVE UP {b}: {exc}", flush=True)
            return []
        ms, mw = (s + n) / 2, (w + e) / 2
        out = []
        for box in ((s, w, ms, mw), (s, mw, ms, e), (ms, w, n, mw), (ms, mw, n, e)):
            out += _fetch_bbox(*box, depth=depth + 1)
        return out


def fetch() -> list[dict]:
    seen: dict[tuple, dict] = {}
    for idx, (s, w, n, e) in enumerate(_tiles(), start=1):
        print(f"tile {idx}/{TILES * TILES}", flush=True)
        for data in _fetch_bbox(s, w, n, e):
            for el in data.get("elements", []):
                key = (el["type"], el["id"])
                if key in seen:
                    continue
                geom = _way_geom(el) if el["type"] == "way" else _relation_geom(el)
                if geom is None or geom.is_empty:
                    continue
                seen[key] = {"geom": geom, "tags": el.get("tags", {})}
    return list(seen.values())

def to_geojson(items: list[dict]) -> dict:
    # approx m2 per deg^2 at Almaty latitude
    m2 = 111_320.0 * 111_320.0 * 0.7274
    feats = []
    for it in items:
        g = it["geom"].simplify(SIMPLIFY_DEG, preserve_topology=True)
        if g.is_empty:
            continue
        if isinstance(g, (Polygon, MultiPolygon)):
            area = g.area * m2
        else:
            continue
        if area < MIN_AREA_M2:
            continue
        tags = it["tags"]
        feats.append(
            {
                "type": "Feature",
                "properties": {
                    "name": tags.get("name", ""),
                    "kind": _kind(tags),
                    "area_m2": round(area),
                },
                "geometry": mapping(g),
            }
        )
    return {"type": "FeatureCollection", "features": feats}


def load_cached() -> list[dict]:
    seen: dict[tuple, dict] = {}
    for f in (ROOT / "data" / "_osm_tiles").glob("*.json"):
        for el in json.loads(f.read_text(encoding="utf-8")).get("elements", []):
            key = (el["type"], el["id"])
            if key in seen:
                continue
            geom = _way_geom(el) if el["type"] == "way" else _relation_geom(el)
            if geom is not None and not geom.is_empty:
                seen[key] = {"geom": geom, "tags": el.get("tags", {})}
    return list(seen.values())


def main() -> None:
    items = load_cached() if "--from-cache" in sys.argv else fetch()
    gj = to_geojson(items)
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(gj, ensure_ascii=False), encoding="utf-8")
    print(f"saved {len(gj['features'])} polygons -> {OUT_PATH} ({OUT_PATH.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()


