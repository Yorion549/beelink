"""BeeLink — map-first UI for Pollinator City hackathon."""

from __future__ import annotations

from pathlib import Path

import streamlit as st
from streamlit_folium import st_folium

from src.map_render import build_map
from src.mock_data import (
    DISTANCE_THRESHOLD_M,
    build_candidates,
    build_graph,
    build_mock_zones,
    connectivity_metrics,
    corridor_edges,
    ensure_mock_geojson,
    haversine_m,
    load_plants,
    simulate,
)

ROOT = Path(__file__).resolve().parent

st.set_page_config(
    page_title="BeeLink",
    page_icon="🐝",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@500;650;700&family=IBM+Plex+Sans:wght@400;500;600&display=swap');

:root {
  --ink: #0B1220;
  --muted: #64748B;
  --line: #E2E8F0;
  --panel: #FFFFFF;
  --bg: #F4F6F8;
  --accent: #0F766E;
  --accent-soft: #CCFBF1;
}

html, body, [class*="css"], .stApp {
  font-family: "IBM Plex Sans", "Segoe UI", sans-serif;
  color: var(--ink);
}

[data-testid="stAppViewContainer"],
[data-testid="stHeader"],
.stApp {
  background: var(--bg) !important;
  color: var(--ink) !important;
}
section[data-testid="stSidebar"] {
  width: 300px !important;
  min-width: 300px !important;
}
[data-testid="stSidebar"] {
  background: var(--panel) !important;
  border-right: 1px solid var(--line);
}
[data-testid="stSidebar"] > div:first-child {
  width: 300px !important;
}
[data-testid="stSidebar"] * {
  color: var(--ink) !important;
}
[data-testid="stSidebar"] .stCaption,
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] {
  color: var(--muted) !important;
}

.block-container {
  padding: 0.55rem 1rem 0.8rem 1rem !important;
  max-width: 100% !important;
}

h1, h2, h3, .brand {
  font-family: Outfit, "Segoe UI", sans-serif !important;
  letter-spacing: -0.03em;
  color: var(--ink) !important;
}

div[data-testid="stMetricValue"] {
  font-family: Outfit, sans-serif !important;
  font-weight: 700;
  color: var(--ink) !important;
}
div[data-testid="stMetricLabel"] {
  color: var(--muted) !important;
}

.topbar {
  display: flex;
  align-items: baseline;
  gap: 0.75rem;
  margin-bottom: 0.2rem;
}
.topbar .brand {
  font-size: 1.5rem;
  font-weight: 700;
  margin: 0;
}
.topbar .tag {
  font-size: 0.78rem;
  background: var(--accent-soft);
  color: #115E59;
  padding: 0.18rem 0.55rem;
  border-radius: 999px;
  font-weight: 600;
}

.panel-card {
  background: #F8FAFC;
  border: 1px solid var(--line);
  border-radius: 12px;
  padding: 0.85rem 0.95rem;
  margin: 0.55rem 0;
}
.panel-card h4 {
  margin: 0.35rem 0;
  font-size: 1rem;
  color: var(--ink);
}
.panel-card p {
  margin: 0.25rem 0;
  font-size: 0.92rem;
  color: #334155;
}
.prio {
  display: inline-block;
  font-size: 0.72rem;
  font-weight: 700;
  padding: 0.12rem 0.5rem;
  border-radius: 999px;
  background: var(--accent-soft);
  color: #115E59;
}
.prio.mid { background: #E2E8F0; color: #334155; }
.prio.low { background: #F1F5F9; color: #64748B; }

.plant-row {
  border-top: 1px solid var(--line);
  padding: 0.65rem 0;
}
.plant-row:first-child { border-top: none; padding-top: 0; }
.plant-row .lat { color: var(--muted); font-size: 0.85rem; }
.plant-row .meta { color: #475569; font-size: 0.86rem; margin-top: 0.2rem; }

iframe { border-radius: 14px; border: 1px solid var(--line) !important; }

#MainMenu { visibility: hidden; }
footer { visibility: hidden; }
header[data-testid="stHeader"] { background: transparent; }

.stButton > button {
  background: var(--accent) !important;
  color: #F8FAFC !important;
  border: none !important;
  border-radius: 10px !important;
  font-weight: 600 !important;
}
.stButton > button:hover {
  background: #0D9488 !important;
  color: #F8FAFC !important;
}
</style>
""",
    unsafe_allow_html=True,
)


@st.cache_data(show_spinner=False)
def _bootstrap():
    ensure_mock_geojson(ROOT / "data" / "almaty_green_mock.geojson")
    zones = build_mock_zones()
    candidates = build_candidates(zones)
    plants_list = load_plants(ROOT / "data" / "plants_kz.json")
    plants = {p["id"]: p for p in plants_list}
    return zones, candidates, plants, plants_list


zones, candidates, plants, plants_list = _bootstrap()

defaults = {
    "k": 0,
    "threshold": int(DISTANCE_THRESHOLD_M),
    "show_candidates": True,
    "show_corridors": True,
    "manual_beds": [],
    "panel": "Симуляция",
    "last_click_key": None,
}
for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value

PANELS = ["Симуляция", "Участки", "Растения", "Слои"]

with st.sidebar:
    st.markdown("## BeeLink")
    st.caption("Алматы · коридоры для опылителей")
    panel = st.radio(
        "Панель",
        PANELS,
        index=PANELS.index(st.session_state.panel),
        label_visibility="collapsed",
    )
    st.session_state.panel = panel
    st.divider()

    if panel == "Симуляция":
        st.markdown("**Лучшие цветники**")
        st.session_state.k = st.slider(
            "Сколько точек добавить автоматически",
            0,
            min(4, len(candidates)),
            st.session_state.k,
            help="Жадный выбор точек с максимальным приростом связности",
        )
        st.caption("Модель сама выбирает самые полезные разрывы на карте.")

    elif panel == "Участки":
        st.markdown("**Рекомендованные места**")
        names = [c["name"] for c in candidates]
        pick = st.selectbox("Участок", names)
        site = next(c for c in candidates if c["name"] == pick)
        prio_class = "prio"
        if site["priority"] == "Средний":
            prio_class = "prio mid"
        elif site["priority"] == "Низкий":
            prio_class = "prio low"
        st.markdown(
            f"""
<div class="panel-card">
  <span class="{prio_class}">{site["priority"]} приоритет</span>
  <h4>{site["name"]}</h4>
  <p><b>{site["area_m2"]} м²</b> · {site["land_type"]}</p>
  <p>{site["reason"]}</p>
</div>
""",
            unsafe_allow_html=True,
        )
        st.markdown("Растения для участка")
        for pid in site["plant_ids"]:
            p = plants.get(pid)
            if not p:
                continue
            st.markdown(
                f"""
<div class="plant-row">
  <b>{p["name_ru"]}</b> <span class="lat">{p["name_lat"]}</span>
  <div class="meta">{p["role"]} · цветение {p["bloom"]}</div>
</div>
""",
                unsafe_allow_html=True,
            )
        st.divider()
        st.markdown("**Свой цветник**")
        st.caption("Клик по карте добавляет точку в симуляцию.")
        if st.session_state.manual_beds:
            st.write(f"Вручную: **{len(st.session_state.manual_beds)}**")
            if st.button("Очистить ручные точки"):
                st.session_state.manual_beds = []
                st.session_state.last_click_key = None
                st.rerun()

    elif panel == "Растения":
        st.markdown("**Каталог**")
        st.caption("Локальная база для Алматы")
        for p in plants_list:
            st.markdown(
                f"""
<div class="panel-card">
  <h4>{p["name_ru"]}</h4>
  <p style="color:#64748B;margin:0;">{p["name_lat"]}</p>
  <p>{p["role"]}</p>
  <p style="color:#64748B;font-size:0.86rem;">Цветение: {p["bloom"]}. {p["notes"]}</p>
</div>
""",
                unsafe_allow_html=True,
            )

    else:
        st.markdown("**Конфиг модели**")
        st.session_state.threshold = st.slider(
            "Порог перелёта, м",
            800,
            4000,
            st.session_state.threshold,
            100,
        )
        st.session_state.show_candidates = st.toggle(
            "Рекомендации на карте",
            st.session_state.show_candidates,
        )
        st.session_state.show_corridors = st.toggle(
            "Модельные коридоры",
            st.session_state.show_corridors,
        )
        st.divider()
        st.markdown(
            """
**Легенда**  
- бирюзовый — ядро сети  
- розовый — изолированная зона  
- жёлтый — новый цветник  
- номера — кандидаты
"""
        )
        st.caption("Демо-данные. Завтра — OSM по всему Алматы.")

manual = list(st.session_state.manual_beds)
result = simulate(
    st.session_state.k,
    zones,
    candidates,
    threshold_m=float(st.session_state.threshold),
)
chosen = list(result["chosen"]) + manual
nodes = zones + [{**c, "kind": "new"} for c in chosen]
graph = build_graph(nodes, threshold_m=float(st.session_state.threshold))
metrics = connectivity_metrics({z["id"] for z in zones}, graph)
lookup = {n["id"]: n for n in nodes}
edges = corridor_edges(graph, lookup)
extra_area = sum(c.get("area_m2", 10) for c in chosen)

st.markdown(
    """
<div class="topbar">
  <p class="brand">BeeLink</p>
  <span class="tag">карта коридоров · Алматы</span>
</div>
""",
    unsafe_allow_html=True,
)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Связность", f"{metrics['score']:.0f}%")
c2.metric("Изоляты", f"{metrics['isolated']}")
c3.metric("Цветники", f"{len(chosen)}")
c4.metric("Площадь", f"{int(extra_area)} м²")

fmap = build_map(
    zones=zones,
    candidates=candidates,
    new_beds=chosen,
    edges=edges,
    metrics=metrics,
    show_candidates=st.session_state.show_candidates,
    show_corridors=st.session_state.show_corridors,
)

map_state = st_folium(
    fmap,
    width=None,
    height=740,
    returned_objects=["last_clicked"],
    use_container_width=True,
)

if st.session_state.panel == "Участки" and map_state and map_state.get("last_clicked"):
    click = map_state["last_clicked"]
    lat, lon = click.get("lat"), click.get("lng")
    if lat is not None and lon is not None:
        click_key = f"{lat:.5f}:{lon:.5f}"
        if click_key != st.session_state.last_click_key:
            too_close = any(
                haversine_m(lat, lon, b["lat"], b["lon"]) < 40
                for b in st.session_state.manual_beds
            )
            if not too_close:
                st.session_state.last_click_key = click_key
                idx = len(st.session_state.manual_beds) + 1
                st.session_state.manual_beds.append(
                    {
                        "id": f"manual_{idx}_{int(lat * 1e5)}_{int(lon * 1e5)}",
                        "name": f"Свой цветник #{idx}",
                        "lat": lat,
                        "lon": lon,
                        "priority": "Ручной",
                        "land_type": "Выбрано на карте",
                        "reason": "Точка добавлена кликом по карте",
                        "area_m2": 10,
                        "plant_ids": ["yarrow", "oregano", "red_clover"],
                        "kind": "new",
                    }
                )
                st.rerun()

st.caption(
    "Связность — доля исходных зон в крупнейшей компоненте модели, не численность пчёл."
)
