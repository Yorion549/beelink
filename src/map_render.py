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
LINK_COLOR = {"light": "#0F766E", "dark": "#5EEAD4"}
OSM_TILES = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
# CARTO dark_all now stamps "API KEY REQUIRED" on every tile. Dark mode keeps
# the same OSM tiles and inverts only the tile pane, so heat and markers stay
# their real colors.
DARK_TILE_CSS = (
    "<style>.leaflet-tile-pane{filter:invert(1) hue-rotate(180deg) "
    "brightness(0.95) contrast(0.92) saturate(0.55)}</style>"
)


def build_base_map(
    heat: list, contours: list | None, show_heat: bool, *, dark: bool = False
) -> folium.Map:
    m = folium.Map(
        location=list(ALMATY_CENTER),
        zoom_start=12,
        tiles=None,
        control_scale=True,
        prefer_canvas=True,
    )
    folium.TileLayer(
        tiles=OSM_TILES,
        attr='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
        name="OpenStreetMap",
        max_zoom=19,
        control=False,
    ).add_to(m)
    # Heat canvas sits above the map and would swallow clicks meant for placing beds.
    extra_css = "<style>.leaflet-heatmap-layer{pointer-events:none!important}</style>"
    if dark:
        extra_css += DARK_TILE_CSS
    m.get_root().html.add_child(folium.Element(extra_css))
    Fullscreen().add_to(m)

    if show_heat and heat:
        HeatMap(
            heat,
            name="Плотность растительности",
            radius=14,
            blur=18,
            min_opacity=0.35 if dark else 0.25,
            max_zoom=15,
            gradient=HEAT_GRADIENT,
        ).add_to(m)

    if contours:
        stroke = "#86efac" if dark else "#166534"
        fill = "#4ade80" if dark else "#22c55e"
        fg = folium.FeatureGroup(name="Контуры зелени", show=True)
        for c in contours:
            folium.GeoJson(
                c,
                style_function=lambda _f, stroke=stroke, fill=fill: {
                    "color": stroke,
                    "weight": 1,
                    "fillColor": fill,
                    "fillOpacity": 0.16 if dark else 0.12,
                    "interactive": False,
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


def build_dynamic_layer(
    picks: list[dict],
    manual: list[dict],
    links: list[tuple],
    *,
    dark: bool = False,
) -> folium.FeatureGroup:
    fg = folium.FeatureGroup(name="Рекомендации посадки")
    link_color = LINK_COLOR["dark" if dark else "light"]

    for a, b in links:
        folium.PolyLine(
            locations=[a, b],
            color=link_color,
            weight=2,
            opacity=0.85,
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
