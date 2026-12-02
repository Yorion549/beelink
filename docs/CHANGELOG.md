# CHANGELOG (новые записи сверху)

## 2026-12-02 (вечер)
- Тёмная тема: переключатель в сайдбаре, отдельные цвета панелей/карточек/кнопок.
  Подложка остаётся OSM: слой тайлов инвертируется (CARTO Dark ставит водяной знак «API key required»).
  Файлы: `app.py`, `src/map_render.py`, `docs/PROJECT.md`.
- Ручной цветник кликом по карте заработал. Причина: `streamlit-folium` запоминает
  `returned_objects` только при создании iframe, а панель «Симуляция» передавала пустой список,
  поэтому клики отбрасывались. Теперь клики запрашиваются всегда; точка ставится на панели
  «Участки» при включённом тумблере. Теплокарта не перехватывает клик. Файлы: `app.py`, `src/map_render.py`.

## 2026-12-02 (день)
- Реальные данные: `src/osm_fetch.py` (Overpass, зеркало maps.mail.ru, User-Agent, адаптивные тайлы,
  кэш) -> `data/almaty_green.geojson` (7423 полигона).
- Новая модель `src/geo_model.py`: кластеры зелёных зон >= 1 га, теплокарта, граф, кандидаты-мосты,
  greedy; Score = доля зелёных массивов в крупнейшей связной группе.
  (Отброшено: вес по площади — Score ~100% из-за горных лесов; вес sqrt(area) — тоже насыщен.)
- `src/map_render.py` переписан: HeatMap плотности + маркеры приоритета (красный/жёлтый/синий),
  связи пунктиром; динамический слой через `feature_group_to_add`.
- `app.py` переписан под реальные данные; параметры URL для пресетов (k, panel, t, contours).
- Фикс "карта пропадает на 2-й загрузке": нельзя кэшировать `folium.Map` (deepcopy тоже ломает);
  кэшируем только данные, карту строим заново каждый запуск.
- Удалены `src/mock_data.py`, `data/almaty_green_mock.geojson`.
- `.gitignore`: `data/_osm_tiles/`, `data/_green_cache.pkl`.

## 2026-12-02 (утро)
- Протокол документации: `.cursor/rules/documentation.mdc`, `AGENTS.md`,
  `docs/PROJECT.md`, `docs/STATUS.md`, `docs/CHANGELOG.md`.

## 2026-12-01
- Map-first UI, светлая тема, тайлы OSM вместо CartoDB. Файлы: `app.py`, `src/map_render.py`,
  `.streamlit/config.toml`.
- Первый прототип на мок-данных; scaffold: `requirements.txt`, `data/plants_kz.json`, README.
