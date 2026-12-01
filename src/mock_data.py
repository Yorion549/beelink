"""Synthetic Almaty green zones + planting candidates for UI prototype."""

from __future__ import annotations

import json
from pathlib import Path

import networkx as nx
import numpy as np
from scipy.spatial import cKDTree
from shapely.geometry import Point, mapping, shape

ALMATY_CENTER = (43.238949, 76.945465)
DISTANCE_THRESHOLD_M = 2000.0
EARTH_M_PER_DEG_LAT = 111_320.0


def _meters_per_deg_lon(lat: float) -> float:
    return EARTH_M_PER_DEG_LAT * np.cos(np.radians(lat))


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6_371_000.0
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dphi = np.radians(lat2 - lat1)
    dlmb = np.radians(lon2 - lon1)
    a = np.sin(dphi / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dlmb / 2) ** 2
    return float(2 * r * np.arcsin(np.sqrt(a)))


_SEED_ZONES = [
    {"id": "gorky", "name": "Парк Горького", "lat": 43.2585, "lon": 76.9560, "r": 0.0045},
    {"id": "panfilov", "name": "Парк Панфиловцев", "lat": 43.2589, "lon": 76.9555, "r": 0.0022},
    {"id": "first_pres", "name": "Парк Первого Президента", "lat": 43.1830, "lon": 76.8865, "r": 0.0060},
    {"id": "botanical", "name": "Ботанический сад", "lat": 43.2250, "lon": 76.9150, "r": 0.0055},
    {"id": "kok_tobe_base", "name": "Зелень у Кок-Тобе", "lat": 43.2315, "lon": 76.9760, "r": 0.0030},
    {"id": "medeu_approach", "name": "Подходы к Медеу", "lat": 43.1570, "lon": 77.0400, "r": 0.0035},
    {"id": "sairan", "name": "Сайран / набережная", "lat": 43.2420, "lon": 76.8700, "r": 0.0030},
    {"id": "dostyk_green", "name": "Сквер у Достык", "lat": 43.2360, "lon": 76.9575, "r": 0.0018},
    {"id": "abay_square", "name": "Сквер у театра Абая", "lat": 43.2435, "lon": 76.9450, "r": 0.0015},
    {"id": "almaty_arena", "name": "Зелень у Almaty Arena", "lat": 43.2740, "lon": 76.9300, "r": 0.0025},
    {"id": "rmk", "name": "Роща Баума", "lat": 43.2700, "lon": 76.9650, "r": 0.0040},
    {"id": "atakent", "name": "Атакент", "lat": 43.2265, "lon": 76.8600, "r": 0.0032},
    {"id": "esentai", "name": "Сквер Esentai", "lat": 43.2185, "lon": 76.9270, "r": 0.0016},
    {"id": "koktem", "name": "Микрорайон Коктем — сквер", "lat": 43.2100, "lon": 76.8800, "r": 0.0020},
    {"id": "orbit", "name": "Орбита — двор/сквер", "lat": 43.2005, "lon": 76.8605, "r": 0.0017},
    {"id": "samal", "name": "Самал — сквер", "lat": 43.2200, "lon": 76.9500, "r": 0.0015},
    {"id": "mcr_zhetisu", "name": "Жетысу — зелёный карман", "lat": 43.2900, "lon": 76.9200, "r": 0.0020},
    {"id": "turksib", "name": "Турксиб — сквер", "lat": 43.3100, "lon": 76.9500, "r": 0.0022},
    {"id": "kalkaman", "name": "Калқаман — газон", "lat": 43.1950, "lon": 76.8400, "r": 0.0018},
    {"id": "duman", "name": "Около Думан", "lat": 43.2650, "lon": 76.9800, "r": 0.0016},
    # Stepping stones so the city reads denser on the map
    {"id": "ascend", "name": "Сквер Ascend / Нурлытау", "lat": 43.2050, "lon": 76.9050, "r": 0.0014},
    {"id": "timiryazev", "name": "Сквер у Тимирязева", "lat": 43.2350, "lon": 76.9000, "r": 0.0015},
    {"id": "zhibek", "name": "Сквер Жібек Жолы", "lat": 43.2560, "lon": 76.9400, "r": 0.0013},
]


def _circle_polygon(lat: float, lon: float, r_deg: float, n: int = 24):
    m_lon = _meters_per_deg_lon(lat)
    coords = []
    for i in range(n):
        ang = 2 * np.pi * i / n
        dlat = r_deg * np.sin(ang)
        dlon = (r_deg * EARTH_M_PER_DEG_LAT / m_lon) * np.cos(ang)
        coords.append((lon + dlon, lat + dlat))
    coords.append(coords[0])
    return shape({"type": "Polygon", "coordinates": [coords]})


def build_mock_zones() -> list[dict]:
    zones = []
    for z in _SEED_ZONES:
        geom = _circle_polygon(z["lat"], z["lon"], z["r"])
        c = geom.centroid
        zones.append(
            {
                "id": z["id"],
                "name": z["name"],
                "kind": "existing",
                "lat": float(c.y),
                "lon": float(c.x),
                "area_m2": float(
                    geom.area * (EARTH_M_PER_DEG_LAT * _meters_per_deg_lon(c.y))
                ),
                "geometry": geom,
            }
        )
    return zones


def build_candidates(zones: list[dict]) -> list[dict]:
    """Strategic gap-fillers between disconnected Almaty clusters."""
    _ = zones
    raw = [
        {
            "id": "c01",
            "name": "Рекомендуемый участок №01",
            "lat": 43.2300,
            "lon": 76.8880,
            "priority": "Высокий",
            "land_type": "Неиспользуемый газон",
            "reason": "Мост западного кластера (Сайран/Атакент) к центру и Ботаническому саду",
            "area_m2": 10,
            "plant_ids": ["yarrow", "oregano", "red_clover"],
        },
        {
            "id": "c02",
            "name": "Рекомендуемый участок №02",
            "lat": 43.2680,
            "lon": 76.9420,
            "priority": "Высокий",
            "land_type": "Разделительная полоса / газон",
            "reason": "Связка севера (Arena / Жетысу) с ядром города",
            "area_m2": 12,
            "plant_ids": ["phacelia", "oregano", "lavender"],
        },
        {
            "id": "c03",
            "name": "Рекомендуемый участок №03",
            "lat": 43.2000,
            "lon": 76.9060,
            "priority": "Высокий",
            "land_type": "Дворовый газон",
            "reason": "Коридор к Парку Первого Президента",
            "area_m2": 10,
            "plant_ids": ["red_clover", "yarrow", "echinacea"],
        },
        {
            "id": "c04",
            "name": "Рекомендуемый участок №04",
            "lat": 43.2900,
            "lon": 76.9550,
            "priority": "Средний",
            "land_type": "Газон у дороги",
            "reason": "Подтягивает Турксиб к роще Баума",
            "area_m2": 10,
            "plant_ids": ["lavender", "echinacea", "oregano"],
        },
        {
            "id": "c05",
            "name": "Рекомендуемый участок №05",
            "lat": 43.1950,
            "lon": 77.0000,
            "priority": "Средний",
            "land_type": "Склон / зелёная полоса",
            "reason": "Промежуточная точка на пути к Медеу",
            "area_m2": 15,
            "plant_ids": ["yarrow", "phacelia", "red_clover"],
        },
        {
            "id": "c06",
            "name": "Рекомендуемый участок №06",
            "lat": 43.1750,
            "lon": 77.0200,
            "priority": "Низкий",
            "land_type": "Обочина / пустырь",
            "reason": "Второй шаг коридора к подходам Медеу",
            "area_m2": 12,
            "plant_ids": ["oregano", "yarrow", "lavender"],
        },
    ]
    out = []
    for c in raw:
        geom = Point(c["lon"], c["lat"]).buffer(0.00035)
        out.append({**c, "kind": "candidate", "geometry": geom})
    return out


def build_graph(nodes: list[dict], threshold_m: float = DISTANCE_THRESHOLD_M) -> nx.Graph:
    g = nx.Graph()
    for n in nodes:
        g.add_node(n["id"], **{k: v for k, v in n.items() if k != "geometry"})
    if len(nodes) < 2:
        return g
    coords = np.array([[n["lat"], n["lon"]] for n in nodes])
    tree = cKDTree(coords)
    r_deg = threshold_m / EARTH_M_PER_DEG_LAT * 1.35
    pairs = tree.query_pairs(r_deg)
    id_list = [n["id"] for n in nodes]
    for i, j in pairs:
        d = haversine_m(coords[i, 0], coords[i, 1], coords[j, 0], coords[j, 1])
        if d <= threshold_m:
            g.add_edge(id_list[i], id_list[j], weight=d)
    return g


def connectivity_metrics(existing_ids: set[str], graph: nx.Graph) -> dict:
    if not existing_ids:
        return {
            "score": 0.0,
            "isolated": 0,
            "largest_component_size": 0,
            "components": 0,
            "isolated_ids": [],
            "core_ids": [],
        }

    components = list(nx.connected_components(graph))
    if not components:
        return {
            "score": 0.0,
            "isolated": len(existing_ids),
            "largest_component_size": 0,
            "components": 0,
            "isolated_ids": sorted(existing_ids),
            "core_ids": [],
        }

    def existing_count(comp: set[str]) -> int:
        return len(comp & existing_ids)

    best = max(components, key=existing_count)
    in_core = best & existing_ids
    isolated = existing_ids - in_core
    score = 100.0 * len(in_core) / len(existing_ids)
    return {
        "score": round(score, 1),
        "isolated": len(isolated),
        "largest_component_size": len(in_core),
        "components": len(components),
        "isolated_ids": sorted(isolated),
        "core_ids": sorted(in_core),
    }


def corridor_edges(graph: nx.Graph, node_lookup: dict[str, dict]):
    return [
        (node_lookup[u], node_lookup[v], data.get("weight", 0.0))
        for u, v, data in graph.edges(data=True)
    ]


def _score_for(zones: list[dict], chosen: list[dict], threshold_m: float) -> float:
    existing_ids = {z["id"] for z in zones}
    nodes = zones + [{**c, "kind": "new"} for c in chosen]
    graph = build_graph(nodes, threshold_m=threshold_m)
    return connectivity_metrics(existing_ids, graph)["score"]


def pick_greedy(
    zones: list[dict],
    candidates: list[dict],
    k: int,
    threshold_m: float,
) -> list[dict]:
    remaining = list(candidates)
    chosen: list[dict] = []
    for _ in range(k):
        if not remaining:
            break
        base = _score_for(zones, chosen, threshold_m)
        best_i = 0
        best_gain = -1.0
        for i, cand in enumerate(remaining):
            gain = _score_for(zones, chosen + [cand], threshold_m) - base
            # tie-break by declared priority
            prio = {"Высокий": 3, "Средний": 2, "Низкий": 1}.get(cand["priority"], 0)
            rank = gain * 100 + prio
            if rank > best_gain:
                best_gain = rank
                best_i = i
        chosen.append(remaining.pop(best_i))
    return chosen


def simulate(
    k: int,
    zones: list[dict],
    candidates: list[dict],
    threshold_m: float = DISTANCE_THRESHOLD_M,
):
    chosen = pick_greedy(zones, candidates, k, threshold_m)
    nodes = zones + [{**c, "kind": "new"} for c in chosen]
    graph = build_graph(nodes, threshold_m=threshold_m)
    existing_ids = {z["id"] for z in zones}
    metrics = connectivity_metrics(existing_ids, graph)
    lookup = {n["id"]: n for n in nodes}
    return {
        "nodes": nodes,
        "chosen": chosen,
        "graph": graph,
        "metrics": metrics,
        "edges": corridor_edges(graph, lookup),
        "extra_area_m2": sum(c["area_m2"] for c in chosen),
    }


def zones_to_geojson(zones: list[dict]) -> dict:
    features = []
    for z in zones:
        features.append(
            {
                "type": "Feature",
                "properties": {
                    "id": z["id"],
                    "name": z["name"],
                    "kind": z.get("kind", "existing"),
                },
                "geometry": mapping(z["geometry"]),
            }
        )
    return {"type": "FeatureCollection", "features": features}


def load_plants(path: Path | None = None) -> list[dict]:
    path = path or Path(__file__).resolve().parents[1] / "data" / "plants_kz.json"
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def ensure_mock_geojson(path: Path | None = None) -> Path:
    path = path or Path(__file__).resolve().parents[1] / "data" / "almaty_green_mock.geojson"
    zones = build_mock_zones()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(zones_to_geojson(zones), f, ensure_ascii=False)
    return path
