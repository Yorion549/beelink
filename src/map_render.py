"""Folium map builder for BeeLink UI."""

from __future__ import annotations

import folium
from folium.features import DivIcon
from folium.plugins import Fullscreen

from src.mock_data import ALMATY_CENTER

# Connected / isolated / new / candidate
COLOR_CORE = "#0F766E"
FILL_CORE = "#5EEAD4"
COLOR_ISO = "#BE123C"
FILL_ISO = "#FDA4AF"
COLOR_NEW = "#CA8A04"
COLOR_EDGE = "#64748B"


def build_map(
    zones: list[dict],
    candidates: list[dict],
    new_beds: list[dict],
    edges: list[tuple[dict, dict, float]],
    metrics: dict,
    show_candidates: bool = True,
    show_corridors: bool = True,
) -> folium.Map:
    m = folium.Map(
        location=list(ALMATY_CENTER),
        zoom_start=12,
        tiles=None,
        control_scale=True,
        prefer_canvas=True,
    )
    folium.TileLayer(
        tiles="https://tile.openstreetmap.org/{z}/{x}/{y}.png",
        attr='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
        name="OpenStreetMap",
        max_zoom=19,
        control=False,
    ).add_to(m)
    Fullscreen().add_to(m)

    isolated = set(metrics.get("isolated_ids", []))
    chosen_ids = {c["id"] for c in new_beds}

    existing_layer = folium.FeatureGroup(name="Зелёные зоны", show=True)
    isolated_layer = folium.FeatureGroup(name="Изолированные", show=True)
    new_layer = folium.FeatureGroup(name="Новые цветники", show=True)
    cand_layer = folium.FeatureGroup(name="Рекомендации", show=True)
    corridor_layer = folium.FeatureGroup(name="Коридоры", show=True)

    for z in zones:
        is_iso = z["id"] in isolated
        color = COLOR_ISO if is_iso else COLOR_CORE
        fill = FILL_ISO if is_iso else FILL_CORE
        layer = isolated_layer if is_iso else existing_layer
        folium.GeoJson(
            z["geometry"].__geo_interface__,
            style_function=lambda _feat, color=color, fill=fill: {
                "color": color,
                "weight": 2,
                "fillColor": fill,
                "fillOpacity": 0.42,
            },
            tooltip=folium.Tooltip(
                f"{z['name']}" + (" · изолирована" if is_iso else " · в ядре сети")
            ),
        ).add_to(layer)

    if show_corridors:
        for a, b, _dist in edges:
            folium.PolyLine(
                locations=[(a["lat"], a["lon"]), (b["lat"], b["lon"])],
                color=COLOR_EDGE,
                weight=1.4,
                opacity=0.4,
                dash_array="4 10",
            ).add_to(corridor_layer)

    for n in new_beds:
        folium.CircleMarker(
            location=(n["lat"], n["lon"]),
            radius=9,
            color="#0F172A",
            fill=True,
            fill_color=COLOR_NEW,
            fill_opacity=0.95,
            popup=folium.Popup(
                f"<b>{n.get('name', 'Цветник')}</b><br>{n.get('reason', '')}",
                max_width=260,
            ),
            tooltip=n.get("name", "Новый цветник"),
        ).add_to(new_layer)

    if show_candidates:
        for i, c in enumerate(candidates, start=1):
            if c["id"] in chosen_ids:
                continue
            folium.Marker(
                location=(c["lat"], c["lon"]),
                tooltip=f"{c['name']} · {c['priority']}",
                popup=folium.Popup(
                    f"<b>{c['name']}</b><br>"
                    f"{c['priority']} приоритет<br>"
                    f"{c['reason']}<br>"
                    f"{c['area_m2']} м²",
                    max_width=280,
                ),
                icon=DivIcon(
                    icon_size=(30, 30),
                    icon_anchor=(15, 15),
                    html=(
                        f'<div style="background:#0F766E;color:#F8FAFC;'
                        f"border-radius:999px;width:28px;height:28px;"
                        f"display:flex;align-items:center;justify-content:center;"
                        f"font:700 12px/1 'Segoe UI',sans-serif;"
                        f'box-shadow:0 2px 8px rgba(15,23,42,.25);">{i}</div>'
                    ),
                ),
            ).add_to(cand_layer)

    existing_layer.add_to(m)
    isolated_layer.add_to(m)
    if show_corridors:
        corridor_layer.add_to(m)
    if show_candidates:
        cand_layer.add_to(m)
    new_layer.add_to(m)
    folium.LayerControl(collapsed=True).add_to(m)
    return m
