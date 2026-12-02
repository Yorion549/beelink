"""Folium map builder for BeeLink.

Static base map (tiles + heatmap + optional contours) is built once and keyed;
dynamic layer (markers, bridges) is passed via `feature_group_to_add` so the
map does not remount (no flicker) when the simulation changes.
"""

from __future__ import annotations

import folium
from folium.features import DivIcon
from folium.plugins import Fullscreen, HeatMap

ALMATY_CENTER = (43.2565, 76.9285)

HEAT_GRADIENT = {
    0.15: "#e8f5e9",
    0.35: "#a5d6a7",
    0.60: "#4caf50",
    0.80: "#1b8a3e",
    1.00: "#0b4f2a",
}
PRIO_COLORS = {"high": "#DC2626", "mid": "#F59E0B", "low": "#2563EB", "manual": "#7C3AED"}


def build_base_map(heat: list, contours: list | None, show_heat: bool) -> folium.Map:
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

    if show_heat and heat:
        HeatMap(
            heat,
            name="Плотность растительности",
            radius=14,
            blur=18,
            min_opacity=0.25,
            max_zoom=15,
            gradient=HEAT_GRADIENT,
        ).add_to(m)

    if contours:
        fg = folium.FeatureGroup(name="Контуры зелени", show=True)
        for c in contours:
            folium.GeoJson(
                c,
                style_function=lambda _f: {
                    "color": "#166534",
                    "weight": 1,
                    "fillColor": "#22c55e",
                    "fillOpacity": 0.12,
                },
            ).add_to(fg)
        fg.add_to(m)
    return m


def _marker_icon(label: str, color: str) -> DivIcon:
    return DivIcon(
        icon_size=(32, 32),
        icon_anchor=(16, 16),
        html=(
            f'<div style="background:{color};color:#fff;border-radius:999px;'
            f"width:30px;height:30px;display:flex;align-items:center;"
            f"justify-content:center;font:700 13px/1 'Segoe UI',sans-serif;"
            f'border:2px solid #fff;box-shadow:0 2px 8px rgba(15,23,42,.45);">{label}</div>'
        ),
    )


def build_dynamic_layer(picks: list[dict], manual: list[dict], links: list[tuple]) -> folium.FeatureGroup:
    fg = folium.FeatureGroup(name="Рекомендации посадки")

    for a, b in links:
        folium.PolyLine(
            locations=[a, b],
            color="#0F766E",
            weight=2,
            opacity=0.8,
            dash_array="6 8",
        ).add_to(fg)

    for i, p in enumerate(picks, start=1):
        color = PRIO_COLORS["high"] if i <= 2 else PRIO_COLORS["mid"] if i <= 4 else PRIO_COLORS["low"]
        prio = "высокий" if i <= 2 else "средний" if i <= 4 else "низкий"
        folium.Marker(
            location=(p["lat"], p["lon"]),
            icon=_marker_icon(str(i), color),
            tooltip=f"Цветник №{i} · приоритет {prio} · +{p.get('gain', 0)}% связности",
            popup=folium.Popup(
                f"<b>Цветник №{i}</b><br>Приоритет: {prio}<br>"
                f"Прирост связности: +{p.get('gain', 0)}%<br>"
                f"Разрыв между зонами: {int(p.get('gap', 0))} м",
                max_width=260,
            ),
        ).add_to(fg)

    for i, p in enumerate(manual, start=1):
        folium.Marker(
            location=(p["lat"], p["lon"]),
            icon=_marker_icon("+", PRIO_COLORS["manual"]),
            tooltip=f"Свой цветник #{i}",
        ).add_to(fg)
    return fg
