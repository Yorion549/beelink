"""Folium map builder for BeeLink UI."""

from __future__ import annotations

import folium
from folium.features import DivIcon
from folium.plugins import Fullscreen

from src.mock_data import ALMATY_CENTER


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
        tiles="OpenStreetMap",
        control_scale=True,
    )
    Fullscreen().add_to(m)

    isolated = set(metrics.get("isolated_ids", []))
    chosen_ids = {c["id"] for c in new_beds}

    existing_layer = folium.FeatureGroup(name="Зелёные зоны", show=True)
    isolated_layer = folium.FeatureGroup(name="Изолированные зоны", show=True)
    new_layer = folium.FeatureGroup(name="Новые цветники", show=True)
    cand_layer = folium.FeatureGroup(name="Рекомендации", show=True)
    corridor_layer = folium.FeatureGroup(name="Коридоры (модель)", show=True)

    for z in zones:
        is_iso = z["id"] in isolated
        color = "#c45c26" if is_iso else "#2f6b3a"
        fill = "#e8a87c" if is_iso else "#7cb083"
        layer = isolated_layer if is_iso else existing_layer
        folium.GeoJson(
            z["geometry"].__geo_interface__,
            style_function=lambda _feat, color=color, fill=fill: {
                "color": color,
                "weight": 2,
                "fillColor": fill,
                "fillOpacity": 0.45,
            },
            tooltip=folium.Tooltip(
                f"{z['name']}" + (" · изолирована" if is_iso else " · в ядре сети")
            ),
        ).add_to(layer)

    if show_corridors:
        for a, b, _dist in edges:
            folium.PolyLine(
                locations=[(a["lat"], a["lon"]), (b["lat"], b["lon"])],
                color="#6b8f71",
                weight=1.5,
                opacity=0.35,
                dash_array="6 8",
            ).add_to(corridor_layer)

    for n in new_beds:
        folium.CircleMarker(
            location=(n["lat"], n["lon"]),
            radius=10,
            color="#1f4e3d",
            fill=True,
            fill_color="#f0c419",
            fill_opacity=0.95,
            popup=folium.Popup(
                f"<b>{n['name']}</b><br>{n.get('reason', '')}",
                max_width=260,
            ),
            tooltip=f"Новый цветник · {n['name']}",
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
                    f"Приоритет: {c['priority']}<br>"
                    f"{c['reason']}<br>"
                    f"Площадь: {c['area_m2']} м²",
                    max_width=280,
                ),
                icon=DivIcon(
                    icon_size=(28, 28),
                    icon_anchor=(14, 14),
                    html=(
                        f'<div style="background:#1f4e3d;color:#f7f3e8;'
                        f"border-radius:50%;width:28px;height:28px;"
                        f"display:flex;align-items:center;justify-content:center;"
                        f'font:600 12px/1 Georgia,serif;border:2px solid #f0c419;">'
                        f"{i}</div>"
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
    folium.LayerControl(collapsed=False).add_to(m)
    return m
