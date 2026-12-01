"""BeeLink — UI prototype / MVP shell for Pollinator City hackathon."""

from __future__ import annotations

from pathlib import Path

import streamlit as st
from streamlit_folium import st_folium

from src.map_render import build_map
from src.mock_data import (
    DISTANCE_THRESHOLD_M,
    build_candidates,
    build_mock_zones,
    ensure_mock_geojson,
    load_plants,
    simulate,
)

ROOT = Path(__file__).resolve().parent

st.set_page_config(
    page_title="BeeLink — зелёные коридоры Алматы",
    page_icon="🐝",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,560;9..144,700&family=Source+Sans+3:wght@400;600;700&display=swap');

html, body, [class*="css"] {
  font-family: "Source Sans 3", sans-serif;
}
.block-container { padding-top: 1.2rem; max-width: 1400px; }
h1, h2, h3, .beelink-brand {
  font-family: Fraunces, Georgia, serif !important;
  letter-spacing: -0.02em;
}
[data-testid="stAppViewContainer"] {
  background:
    radial-gradient(1200px 500px at 10% -10%, #dce8c8 0%, transparent 55%),
    radial-gradient(900px 420px at 100% 0%, #efe6c9 0%, transparent 50%),
    linear-gradient(180deg, #f4f1e8 0%, #eef2e6 40%, #f7f5ef 100%);
}
[data-testid="stSidebar"] {
  background: linear-gradient(180deg, #1f4e3d 0%, #16382c 100%);
}
[data-testid="stSidebar"] * { color: #f3efe4 !important; }
[data-testid="stSidebar"] .stSlider label { color: #f3efe4 !important; }
.metric-card {
  background: rgba(255,255,255,0.72);
  border: 1px solid rgba(31,78,61,0.12);
  border-radius: 14px;
  padding: 1rem 1.1rem;
  backdrop-filter: blur(6px);
}
.metric-card .label {
  font-size: 0.85rem;
  color: #4d5c52;
  margin-bottom: 0.25rem;
}
.metric-card .value {
  font-family: Fraunces, Georgia, serif;
  font-size: 2rem;
  color: #1f4e3d;
  line-height: 1.1;
}
.hero-sub {
  color: #3d4f44;
  font-size: 1.05rem;
  max-width: 52rem;
}
.plant-card, .site-card {
  background: rgba(255,255,255,0.8);
  border: 1px solid rgba(31,78,61,0.14);
  border-radius: 14px;
  padding: 0.9rem 1rem;
  margin-bottom: 0.75rem;
}
.badge {
  display: inline-block;
  font-size: 0.75rem;
  font-weight: 700;
  padding: 0.15rem 0.55rem;
  border-radius: 999px;
  background: #f0c419;
  color: #1f4e3d;
}
.badge.mid { background: #dce8c8; }
.badge.low { background: #e7e2d6; }
.disclaimer {
  font-size: 0.85rem;
  color: #5a685f;
  margin-top: 0.4rem;
}
.stButton>button {
  background: #1f4e3d;
  color: #f7f3e8;
  border: none;
  border-radius: 10px;
  font-weight: 600;
}
div[data-testid="stMetricValue"] {
  font-family: Fraunces, Georgia, serif;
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
    plants = {p["id"]: p for p in load_plants(ROOT / "data" / "plants_kz.json")}
    return zones, candidates, plants


zones, candidates, plants = _bootstrap()

with st.sidebar:
    st.markdown("### BeeLink Simulator")
    st.caption("Демо на условных данных Алматы · прототип UI")
    k = st.slider("Новые цветники в симуляции", 0, min(4, len(candidates)), 0)
    threshold = st.slider(
        "Порог перелёта опылителей, м",
        800,
        4000,
        int(DISTANCE_THRESHOLD_M),
        100,
    )
    show_candidates = st.checkbox("Показать рекомендации на карте", True)
    show_corridors = st.checkbox("Показать модельные коридоры", True)
    st.markdown("---")
    st.markdown("**Слои смысла**")
    st.markdown(
        """
- зелёный — зона в ядре сети  
- терракота — изолированная зона  
- жёлтый маркер — уже «посаженный» цветник  
- номера — кандидаты под посадку
"""
    )
    st.markdown("---")
    st.caption("Прототип для оценки UI/UX командой. Завтра подключим OSM и оптимизатор.")

st.title("BeeLink")
st.markdown(
    '<p class="hero-sub">Умная карта зелёных коридоров для опылителей в Алматы. '
    "Находим разрывы между парками и скверами и показываем, где небольшой цветник "
    "даст максимум связности сети.</p>",
    unsafe_allow_html=True,
)

result = simulate(k, zones, candidates, threshold_m=float(threshold))
metrics = result["metrics"]
chosen = result["chosen"]

m1, m2, m3, m4 = st.columns(4)
m1.metric("Связность исходных зон", f"{metrics['score']:.0f}%")
m2.metric("Изолированные зоны", f"{metrics['isolated']}")
m3.metric("Новые цветники", f"{len(chosen)}")
m4.metric("Доп. площадь", f"{int(result['extra_area_m2'])} м²")

st.markdown(
    '<p class="disclaimer">Связность — доля исходных зелёных зон в крупнейшей связанной группе. '
    "Это показатель модели, а не измеренная численность опылителей. "
    "Сейчас на карте демо-набор зон (не полный OSM).</p>",
    unsafe_allow_html=True,
)

left, right = st.columns([1.55, 1], gap="large")

with left:
    st.subheader("Карта коридоров")
    fmap = build_map(
        zones=zones,
        candidates=candidates,
        new_beds=chosen,
        edges=result["edges"],
        metrics=metrics,
        show_candidates=show_candidates,
        show_corridors=show_corridors,
    )
    st_folium(fmap, width=None, height=620, returned_objects=[])

with right:
    st.subheader("Рекомендации")
    if not candidates:
        st.info("Кандидаты появятся после анализа территории.")
    focus = candidates[0] if not chosen else chosen[-1]
    # Also list all candidates as selectable for UX poking
    names = [c["name"] for c in candidates]
    default_ix = 0
    if chosen:
        default_ix = min(
            next((i for i, c in enumerate(candidates) if c["id"] == chosen[-1]["id"]), 0),
            len(names) - 1,
        )
    pick = st.selectbox("Участок", names, index=default_ix)
    site = next(c for c in candidates if c["name"] == pick)

    badge_class = "badge"
    if site["priority"] == "Средний":
        badge_class = "badge mid"
    elif site["priority"] == "Низкий":
        badge_class = "badge low"

    st.markdown(
        f"""
<div class="site-card">
  <span class="{badge_class}">{site["priority"]} приоритет</span>
  <h3 style="margin:0.55rem 0 0.35rem 0;">{site["name"]}</h3>
  <p style="margin:0.2rem 0;"><b>Площадь цветника:</b> {site["area_m2"]} м²</p>
  <p style="margin:0.2rem 0;"><b>Тип территории:</b> {site["land_type"]}</p>
  <p style="margin:0.2rem 0;"><b>Причина выбора:</b> {site["reason"]}</p>
</div>
""",
        unsafe_allow_html=True,
    )

    st.markdown("#### Предварительные варианты растений")
    for pid in site["plant_ids"]:
        p = plants.get(pid)
        if not p:
            continue
        st.markdown(
            f"""
<div class="plant-card">
  <b>{p["name_ru"]}</b> <span style="color:#66756b;">· {p["name_lat"]}</span><br/>
  {p["role"]}<br/>
  <span style="color:#4d5c52;font-size:0.9rem;">Цветение: {p["bloom"]}. {p["notes"]}</span>
</div>
""",
            unsafe_allow_html=True,
        )

st.markdown("---")
st.caption(
    "BeeLink · кейс POLLINATOR CITY · прототип интерфейса. "
    "Maximum biodiversity benefit with minimum planting resources."
)
