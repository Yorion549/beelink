# BeeLink

Умная карта зелёных коридоров для опылителей (кейс POLLINATOR CITY, Алматы).
Теплокарта плотности растительности (OpenStreetMap) + маркеры приоритетных цветников +
симулятор связности (Pollinator Connectivity Score).

## Запуск (Windows)

```powershell
cd c:\dev\beelink
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
streamlit run app.py
```

Данные (`data/almaty_green.geojson`) уже в репозитории. Перекачать: `python -u -m src.osm_fetch`
(долго, Overpass нестабилен).

Документация проекта: `docs/PROJECT.md` (ТЗ), `docs/STATUS.md` (статус), `docs/CHANGELOG.md`.

## Питч (черновик)

> Города уже инвестируют в озеленение, но количество зелёных зон не всегда означает их
> экологическую эффективность. BeeLink показывает, где даже небольшой цветник может соединить
> изолированные территории. Мы предлагаем не просто озеленять больше, а озеленять умнее.
