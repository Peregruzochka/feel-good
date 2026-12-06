# 02: Луч движется по закону — страница без телепортов

**What to build:** end-to-end поведение в приложении: луч никогда не телепортирует. При старте свободный ход сменяется плавной погоней при первых метках; после отправки периода темп применяется мгновенно с сохранением фазы, а малые расхождения добираются погоней; при молчании меток или разрыве WS луч спокойно продолжает качаться на последнем темпе; метки-выбросы молча игнорируются. Отображение всегда выглядит намеренным — «гонщик догоняет гонщика», а не «оборудование сошло с ума».

**Blocked by:** 01 (закон погони — чистый модуль + Node-тесты).

**Status:** done

- [x] Приход метки меняет луч только через скорость закона: мгновенного пере-якорения фазы больше нет; метки продолжают обновлять оценки сдвига часов и полупериода (среднее сдвига, медиана окна — как сейчас).
- [x] Фаза луча — собственный интегратор: каждый кадр продвигается по закону на обоих канвасах (полная полоса и компактный виджет); режим reduced motion остался прежним (замороженный луч).
- [x] Деградация без телепорта: метки молчат дольше порога свежести или WS закрыт → множитель 1, луч держит последний темп, без видимого события; переход на free-run формулу по абсолютному времени убран; возврат меток → погоня от текущей позиции.
- [x] После успешной отправки — мгновенный переход на отправленный темп с сохранением фазы (текущее поведение сохранено), окно интервалов сбрасывается; метка старого темпа «в полёте» отбрасывается фильтром.
- [x] Диагностика: ошибка и множитель пишутся в консоль браузера (не на экран); URL-параметр `?phase=<доля цикла>` сдвигает свободный старт луча, воспроизводя погоню с заданной ошибкой и знаком (~3 строки, на обычный запуск не влияет).
- [x] Ручной прогон по чек-листу (запуск приложения, как в тикетах 04–05): старт — плавная погоня при первых метках; отправка периода — без телепорта; молчание меток — луч держит темп; реконнект WS — погоня без скачка; `?phase=` с большим сдвигом — полная погоня, укладывающаяся ≈ в период. Node-тесты тикета 01 и pytest зелёные.

## Comments

- **2026-12-06, review fixes**: two review rounds on top of the implementation commit `80abc67` — `195b441` (standards axis): quarter-half dt cap (the original 1 s cap allowed a single-frame jump of many half-cycles at small half), `currentHalf()`/`wrapPhase()` helpers, logRace pairs the pre-step error with its multiplier; `0c84495` (spec axis): `stopLoop()` resets the frame clock so the first frame after a planned pause runs with dt=0 — the strip continues from the frozen position and races, no fast-forward (the dt cap remains only as an in-loop stall guard). Both axes clean after fixes; declined deliberately: unified resetSync helper (two genuinely different reset rituals), "done" outside the five canonical triage labels (repo practice).
- **2026-12-06, closed (user verdict «закрывай»)**: manual checklist passed in the running app (final code, single instance after killing a stray duplicate launch); Node 18/18 + pytest 15/15 green. Feature racer-catchup complete — both tickets done.
