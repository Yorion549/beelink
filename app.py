"""BeeLink — map-first UI for Pollinator City hackathon (real OSM data)."""

from __future__ import annotations

import json
import pickle
from pathlib import Path

import streamlit as st
from streamlit_folium import st_folium

from src.geo_model import GREEN_PATH, GreenData, Model, load_green, to_m
from src.map_render import build_base_map, build_dynamic_layer

ROOT = Path(__file__).resolve().parent
CACHE_PATH = ROOT / "data" / "_green_cache.pkl"

st.set_page_config(
    page_title="BeeLink",
    page_icon="🐝",
    layout="wide",
    initial_sidebar_state="expanded",
)

KMAX = 10
PANELS = ["Симуляция", "Участки", "Растения", "Слои"]

defaults = {
    "k": 0,
    "threshold": 500,
    "show_heat": True,
    "show_contours": False,
    "show_links": True,
    "manual_beds": [],
    "panel": "Симуляция",
    "last_click_key": None,
    "place_mode": True,
}
for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value

# deep links for demo/testing: ?k=6&panel=Участки&t=500&contours=1&theme=dark
if "qp_done" not in st.session_state:
    st.session_state.qp_done = True
    qp = st.query_params
    if "k" in qp and qp["k"].isdigit():
        st.session_state.k = min(int(qp["k"]), KMAX)
    if qp.get("panel") in PANELS:
        st.session_state.panel = qp["panel"]
    if "t" in qp and qp["t"].isdigit():
        st.session_state.threshold = int(qp["t"])
    if qp.get("contours") == "1":
        st.session_state.show_contours = True
    if "theme_choice" not in st.session_state:
        st.session_state.theme_choice = "Тёмная" if qp.get("theme") == "dark" else "Светлая"
if "theme_choice" not in st.session_state:
    st.session_state.theme_choice = "Светлая"

dark = st.session_state.theme_choice == "Тёмная"


def theme_css(dark: bool) -> str:
    if dark:
        palette = """
  --ink: #E7EEF5; --muted: #93A4B8; --line: #2A3A4A; --panel: #121A22;
  --bg: #0B1117; --card: #1A2632; --card-text: #D5E0EC; --meta: #A8B8C9;
  --accent: #2DD4BF; --accent-hover: #5EEAD4; --accent-soft: #134E4A; --tag: #99F6E4;
  --on-accent: #042F2E; --field: #15202B; --field-hover: #1E2C3A;
"""
    else:
        palette = """
  --ink: #0B1220; --muted: #64748B; --line: #E2E8F0; --panel: #FFFFFF;
  --bg: #F4F6F8; --card: #F8FAFC; --card-text: #334155; --meta: #475569;
  --accent: #0F766E; --accent-hover: #0D9488; --accent-soft: #CCFBF1; --tag: #115E59;
  --on-accent: #F8FAFC; --field: #FFFFFF; --field-hover: #F8FAFC;
"""
    return f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@500;650;700&family=IBM+Plex+Sans:wght@400;500;600&display=swap');

:root {{ {palette} }}
html, body, [class*="css"], .stApp {{ font-family: "IBM Plex Sans", "Segoe UI", sans-serif; color: var(--ink); }}
[data-testid="stAppViewContainer"], [data-testid="stHeader"], .stApp {{ background: var(--bg) !important; color: var(--ink) !important; }}
section[data-testid="stSidebar"] {{ width: 310px !important; min-width: 310px !important; background: var(--panel) !important; color: var(--ink) !important; border-right: 1px solid var(--line); }}
[data-testid="stSidebar"] {{ background: var(--panel) !important; color: var(--ink) !important; }}
[data-testid="stSidebar"] > div:first-child {{ width: 310px !important; }}
[data-testid="stSidebar"] h1, [data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3,
[data-testid="stWidgetLabel"] p, [data-testid="stWidgetLabel"] label,
[data-testid="stRadio"] label p, [data-testid="stToggle"] label p {{ color: var(--ink) !important; }}
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {{ color: var(--muted) !important; }}
[data-testid="stMain"] [data-testid="stMarkdownContainer"] p {{ color: var(--ink); }}
.block-container {{ padding: 0.55rem 1rem 0.8rem 1rem !important; max-width: 100% !important; }}
h1, h2, h3, .brand {{ font-family: Outfit, "Segoe UI", sans-serif !important; letter-spacing: -0.03em; color: var(--ink) !important; }}
div[data-testid="stMetricValue"] {{ font-family: Outfit, sans-serif !important; font-weight: 700; color: var(--ink) !important; }}
div[data-testid="stMetricLabel"] p, div[data-testid="stMetricLabel"] {{ color: var(--muted) !important; }}
hr, [data-testid="stDivider"] {{ border-color: var(--line) !important; }}
.topbar {{ display: flex; align-items: baseline; gap: 0.75rem; margin-bottom: 0.2rem; flex-wrap: wrap; }}
.topbar .brand {{ font-size: 1.5rem; font-weight: 700; margin: 0; }}
.topbar .tag {{ font-size: 0.78rem; background: var(--accent-soft); color: var(--tag); padding: 0.18rem 0.55rem; border-radius: 999px; font-weight: 600; }}
.panel-card {{ background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 0.85rem 0.95rem; margin: 0.55rem 0; }}
.panel-card h4 {{ margin: 0.35rem 0; font-size: 1rem; color: var(--ink); }}
.panel-card p {{ margin: 0.25rem 0; font-size: 0.92rem; color: var(--card-text); }}
.prio {{ display: inline-block; font-size: 0.72rem; font-weight: 700; padding: 0.12rem 0.5rem; border-radius: 999px; color: #fff !important; }}
.prio.high {{ background: #DC2626; }} .prio.mid {{ background: #F59E0B; color: #1C1917 !important; }} .prio.low {{ background: #2563EB; }}
.plant-row {{ border-top: 1px solid var(--line); padding: 0.65rem 0; }}
.plant-row:first-child {{ border-top: none; padding-top: 0; }}
.plant-row .lat, .muted {{ color: var(--muted); font-size: 0.85rem; }}
.plant-row .meta {{ color: var(--meta); font-size: 0.86rem; margin-top: 0.2rem; }}
.legend-row {{ display:flex; align-items:center; gap:.5rem; margin:.25rem 0; font-size:.9rem; color: var(--ink); }}
.legend-dot {{ width:14px; height:14px; border-radius:999px; display:inline-block; }}
.legend-scale {{ display:flex; justify-content:space-between; font-size:.78rem; color: var(--muted); }}
.legend-bar {{ height:10px; border-radius:6px; background:linear-gradient(90deg,#e8f5e9,#a5d6a7,#4caf50,#1b8a3e,#0b4f2a); margin:.35rem 0 .15rem; }}
.place-banner {{ background: var(--accent-soft); color: var(--tag); border-radius: 10px; padding: 0.45rem 0.75rem; font-size: 0.88rem; font-weight: 600; margin: 0.15rem 0 0.45rem; }}
.bed-line {{ color: var(--ink); font-size: 0.88rem; padding-top: 0.35rem; }}
iframe {{ border-radius: 14px; border: 1px solid var(--line) !important; }}
#MainMenu {{ visibility: hidden; }} footer {{ visibility: hidden; }}
header[data-testid="stHeader"] {{ background: transparent; }}
button[data-testid="stBaseButton-primary"] {{ background: var(--accent) !important; color: var(--on-accent) !important; border: none !important; border-radius: 10px !important; font-weight: 600 !important; }}
button[data-testid="stBaseButton-primary"]:hover {{ background: var(--accent-hover) !important; color: var(--on-accent) !important; }}
button[data-testid="stBaseButton-secondary"] {{ background: var(--field) !important; color: var(--ink) !important; border: 1px solid var(--line) !important; border-radius: 10px !important; }}
div[data-baseweb="select"] > div {{ background: var(--field) !important; border-color: var(--line) !important; color: var(--ink) !important; }}
div[data-baseweb="select"] span, div[data-baseweb="select"] svg {{ color: var(--ink) !important; fill: var(--ink) !important; }}
div[data-baseweb="popover"], ul[role="listbox"], li[role="option"] {{ background: var(--panel) !important; color: var(--ink) !important; }}
li[role="option"]:hover, li[aria-selected="true"] {{ background: var(--field-hover) !important; }}
[data-testid="stSlider"] [data-testid="stTickBarMin"], [data-testid="stSlider"] [data-testid="stTickBarMax"] {{ color: var(--muted) !important; }}
[data-testid="stButtonGroup"] button {{ background: var(--field) !important; color: var(--ink) !important; border-color: var(--line) !important; }}
[data-testid="stButtonGroup"] button[aria-checked="true"], [data-testid="stButtonGroup"] button[aria-pressed="true"] {{ background: var(--accent) !important; color: var(--on-accent) !important; border-color: var(--accent) !important; }}
[data-testid="stAlert"] {{ background: var(--card) !important; color: var(--ink) !important; }}
</style>
"""


st.markdown(theme_css(dark), unsafe_allow_html=True)


# ---------------- data ----------------

@st.cache_resource(show_spinner="Загружаю карту зелени Алматы…")
def get_green() -> GreenData | None:
    if not GREEN_PATH.exists():
        return None
    if CACHE_PATH.exists() and CACHE_PATH.stat().st_mtime > GREEN_PATH.stat().st_mtime:
        with CACHE_PATH.open("rb") as f:
            return pickle.load(f)
    data = load_green()
    with CACHE_PATH.open("wb") as f:
        pickle.dump(data, f)
    return data


@st.cache_resource(show_spinner="Строю граф связности…")
def get_model(threshold: int) -> Model:
    return Model(get_green(), float(threshold))


@st.cache_data(show_spinner="Ищу лучшие места для цветников…")
def get_picks(threshold: int) -> list[dict]:
    return get_model(threshold).greedy(KMAX)


@st.cache_data(show_spinner=False)
def get_contours() -> list:
    """GeoJSON dicts (lat/lon) of green clusters, simplified. Cached as plain data."""
    from pyproj import Transformer
    from shapely.geometry import mapping
    from shapely.ops import transform

    back = Transformer.from_crs("EPSG:32643", "EPSG:4326", always_xy=True)
    return [
        mapping(transform(lambda x, y, z=None: back.transform(x, y), c["geom"].simplify(8)))
        for c in get_green().clusters
    ]


def make_base_map(show_heat: bool, show_contours: bool, dark_map: bool):
    # NOTE: never cache the folium.Map object itself: st_folium mutates it.
    # Rebuilding each run is fine: streamlit-folium hashes the normalized JS,
    # so identical content => no remount => no flicker.
    return build_base_map(
        get_green().heat,
        get_contours() if show_contours else None,
        show_heat,
        dark=dark_map,
    )

@st.cache_data(show_spinner=False)
def get_plants():
    with (ROOT / "data" / "plants_kz.json").open(encoding="utf-8") as f:
        return json.load(f)


green = get_green()
if green is None:
    st.error("Нет данных OSM: запусти `python -m src.osm_fetch` (создаст data/almaty_green.geojson).")
    st.stop()

plants_list = get_plants()


def prio_of(i: int) -> tuple[str, str]:
    if i <= 2:
        return "high", "Высокий"
    if i <= 4:
        return "mid", "Средний"
    return "low", "Низкий"


def plants_for(i: int) -> list[dict]:
    n = len(plants_list)
    return [plants_list[(i * 2 + j) % n] for j in range(3)]


def ha(m2: float) -> str:
    return f"{m2 / 10_000:.1f} га"


with st.sidebar:
    st.markdown("## BeeLink")
    st.caption("Алматы · коридоры для опылителей")
    st.segmented_control(
        "Тема",
        ["Светлая", "Тёмная"],
        key="theme_choice",
        required=True,
        label_visibility="visible",
        width="stretch",
    )
    panel = st.radio(
        "Панель", PANELS, index=PANELS.index(st.session_state.panel), label_visibility="collapsed"
    )
    st.session_state.panel = panel
    st.divider()

    model = get_model(st.session_state.threshold)
    picks_all = get_picks(st.session_state.threshold)

    if panel == "Симуляция":
        st.markdown("**Лучшие цветники**")
        st.session_state.k = st.slider(
            "Сколько цветников добавить",
            0,
            max(1, len(picks_all)),
            min(st.session_state.k, len(picks_all)),
            help="Жадный выбор: каждый следующий даёт максимальный прирост связности",
        )
        st.caption(
            "Номера на карте — порядок посадки. Красные — самый высокий приоритет, "
            "синие — низкий."
        )

    elif panel == "Участки":
        st.markdown("**Рекомендованные места**")
        if not picks_all:
            st.info("При таком пороге перелёта разрывов для одного цветника нет.")
        else:
            labels = [f"№{i} · +{p['gain']}% связности" for i, p in enumerate(picks_all, 1)]
            sel = st.selectbox("Участок", labels)
            idx = labels.index(sel) + 1
            p = picks_all[idx - 1]
            cls, ptxt = prio_of(idx)
            ca, cb = (model.data.clusters[t] for t in p["pair"])
            st.markdown(
                f"""
<div class="panel-card">
  <span class="prio {cls}">{ptxt} приоритет</span>
  <h4>Цветник №{idx}</h4>
  <p><b>10 м²</b> · газон или свободная полоса</p>
  <p>Соединяет зелёные массивы {ha(ca['area'])} и {ha(cb['area'])}. Разрыв {int(p['gap'])} м —
  цветник сокращает перелёт опылителей вдвое.</p>
  <p>Прирост связности: <b>+{p['gain']}%</b></p>
</div>
""",
                unsafe_allow_html=True,
            )
            st.markdown("Растения для участка")
            for pl in plants_for(idx):
                st.markdown(
                    f"""
<div class="plant-row">
  <b>{pl["name_ru"]}</b> <span class="lat">{pl["name_lat"]}</span>
  <div class="meta">{pl["role"]} · цветение {pl["bloom"]}</div>
</div>
""",
                    unsafe_allow_html=True,
                )
            st.caption("Окончательный подбор зависит от почвы, освещения и рекомендаций специалистов.")
        st.divider()
        st.markdown("**Свой цветник**")
        st.toggle("Ставить кликом по карте", key="place_mode")
        st.caption("Клик по пустому месту карты добавляет точку в симуляцию. Клик по номеру открывает рекомендацию.")
        beds = st.session_state.manual_beds
        if beds:
            st.write(f"Вручную: **{len(beds)}**")
            if any(not touch for touch in model.links_for(beds)):
                st.caption(
                    "Точка дальше порога перелёта от зелёных массивов на Score не влияет. "
                    "Поставьте её ближе к разрыву между парками."
                )
            for i, bed in enumerate(beds):
                bed_id = bed.get("id") or f"{bed['lat']:.5f}:{bed['lon']:.5f}:{i}"
                left, right = st.columns([4, 1])
                left.markdown(
                    f'<div class="bed-line">#{i + 1} · {bed["lat"]:.4f}, {bed["lon"]:.4f}</div>',
                    unsafe_allow_html=True,
                )
                if right.button("✕", key=f"del_bed_{bed_id}", help="Удалить эту точку", type="secondary"):
                    st.session_state.manual_beds.pop(i)
                    st.rerun()
            if st.button("Очистить ручные точки", type="secondary"):
                st.session_state.manual_beds = []
                st.rerun()
        elif st.session_state.place_mode:
            st.caption("Пока нет своих точек.")

    elif panel == "Растения":
        st.markdown("**Каталог**")
        st.caption("Локальная база для Алматы")
        for pl in plants_list:
            st.markdown(
                f"""
<div class="panel-card">
  <h4>{pl["name_ru"]}</h4>
  <p class="muted">{pl["name_lat"]}</p>
  <p>{pl["role"]}</p>
  <p class="muted">Цветение: {pl["bloom"]}. {pl["notes"]}</p>
</div>
""",
                unsafe_allow_html=True,
            )

    else:
        st.markdown("**Конфиг модели**")
        st.session_state.threshold = st.select_slider(
            "Порог перелёта опылителей, м",
            options=[200, 300, 400, 500, 750, 1000, 1500, 2000],
            value=st.session_state.threshold,
        )
        st.session_state.show_heat = st.toggle("Теплокарта растительности", st.session_state.show_heat)
        st.session_state.show_contours = st.toggle("Контуры зелёных массивов", st.session_state.show_contours)
        st.session_state.show_links = st.toggle("Связи цветников", st.session_state.show_links)
        st.divider()
        st.markdown("**Легенда**")
        st.markdown(
            '<div class="legend-bar"></div>'
            '<div class="legend-scale"><span>мало зелени</span><span>много</span></div>',
            unsafe_allow_html=True,
        )
        st.markdown(
            '<div class="legend-row"><span class="legend-dot" style="background:#DC2626"></span>высокий приоритет</div>'
            '<div class="legend-row"><span class="legend-dot" style="background:#F59E0B"></span>средний</div>'
            '<div class="legend-row"><span class="legend-dot" style="background:#2563EB"></span>низкий</div>'
            '<div class="legend-row"><span class="legend-dot" style="background:#7C3AED"></span>свой цветник</div>',
            unsafe_allow_html=True,
        )

# ---------------- simulation ----------------

model = get_model(st.session_state.threshold)
picks_all = get_picks(st.session_state.threshold)
k = min(st.session_state.k, len(picks_all))
picks = picks_all[:k]
manual = list(st.session_state.manual_beds)

links = [p["touch"] for p in picks] + model.links_for(manual)
base = model.metrics([])
cur = model.metrics(links)
extra_area = 10 * (len(picks) + len(manual))

bridge_lines = []
if st.session_state.show_links:
    for p in picks:
        bridge_lines += model.lines_for(p["lat"], p["lon"], p["touch"], limit=2)
    for m_, t_ in zip(manual, model.links_for(manual)):
        if t_:
            bridge_lines += model.lines_for(m_["lat"], m_["lon"], t_, limit=2)

st.markdown(
    '<div class="topbar"><p class="brand">BeeLink</p>'
    '<span class="tag">плотность зелени и приоритет посадки · Алматы</span></div>',
    unsafe_allow_html=True,
)

c1, c2, c3, c4 = st.columns(4)
c1.metric(
    "Связность (Score)",
    f"{cur['score']:.0f}%",
    delta=f"{cur['score'] - base['score']:+.1f} п.п." if (picks or manual) else None,
)
c2.metric(
    "Изолированных массивов",
    f"{cur['isolated']}",
    delta=f"{cur['isolated'] - base['isolated']:+d}" if (picks or manual) else None,
    delta_color="inverse",
)
c3.metric("Новые цветники", f"{len(picks) + len(manual)}")
c4.metric("Доп. площадь", f"{extra_area} м²")

placing = st.session_state.panel == "Участки" and st.session_state.place_mode
if placing:
    st.markdown(
        '<div class="place-banner">Режим постановки: кликните по карте, чтобы добавить свой цветник.</div>',
        unsafe_allow_html=True,
    )

base_map = make_base_map(st.session_state.show_heat, st.session_state.show_contours, dark)
dyn = build_dynamic_layer(picks, manual, bridge_lines, dark=dark)

# returned_objects is stored inside the Leaflet iframe only on first create.
# Always ask for clicks: the default panel used to pass [] and clicks were dropped.
# Key includes the theme so switching light/dark rebuilds the basemap once.
map_state = st_folium(
    base_map,
    key=f"map3_{int(dark)}_{st.session_state.show_heat}_{st.session_state.show_contours}",
    feature_group_to_add=dyn,
    width=None,
    height=720,
    use_container_width=True,
    returned_objects=["last_clicked", "last_object_clicked", "last_object_clicked_tooltip"],
)


def _on_marker(lat: float, lon: float, state: dict) -> bool:
    """True when this click hit a recommendation / manual pin, not empty map."""
    tip = (state.get("last_object_clicked_tooltip") or "").lower()
    obj = state.get("last_object_clicked") or {}
    olat, olon = obj.get("lat"), obj.get("lng")
    if olat is None or olon is None or "цветник" not in tip:
        return False
    return abs(olat - lat) < 1e-4 and abs(olon - lon) < 1e-4


if map_state and map_state.get("last_clicked"):
    click = map_state["last_clicked"]
    lat, lon = click.get("lat"), click.get("lng")
    if lat is not None and lon is not None:
        click_key = f"{lat:.5f}:{lon:.5f}"
        if click_key != st.session_state.last_click_key:
            st.session_state.last_click_key = click_key
            if placing and not _on_marker(lat, lon, map_state):
                st.session_state.manual_beds.append({"lat": lat, "lon": lon, "id": click_key})
                st.rerun()

st.caption(
    f"Связность — доля зелёных массивов (от 1 га) в крупнейшей связной группе "
    f"(порог перелёта {st.session_state.threshold} м). Это показатель модели, "
    f"а не численность опылителей. Данные: OpenStreetMap."
)




