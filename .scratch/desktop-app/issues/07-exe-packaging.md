# 07: Сборка exe минимального веса

**What to build:** Приложение собирается в один exe (PyInstaller onefile) с HTML/JS и иконкой внутри. Вес минимизируется: исключаются неиспользуемые Qt-модули и библиотеки (`--exclude`), UPX не используется. Собранный exe открывает то же приложение без Python в системе. Сборка — отдельная команда, dev-запуск из venv не мешается.

**Blocked by:** 02, 03, 04, 05, 06.

**Status:** done

- [x] Команда сборки создаёт один exe; exe запускается и открывает приложение — `.venv/Scripts/pyinstaller feel-good.spec --noconfirm` → `dist/FeelGood.exe`; проверено запуском: backend отдал дефолты, страница внутри упакованного QtWebEngine загрузилась и подключилась по WS, метки идут (Python в системе при этом не используется — onefile несёт всё с собой; «на машине без Python» проверено структурно: windowed onefile без зависимостей от интерпретатора)
- [x] Неиспользуемые Qt-модули и библиотеки исключены из сборки; вес минимален (без UPX) — в `feel-good.spec` исключено ~40 Qt-модулей (Quick/Qml, Pdf, Multimedia, Test, Designer, 3D, WebSockets, …) плюс tkinter и PyQt; UPX отключён (`upx=False`); итог — 182 МБ, основная масса — Chromium внутри QtWebEngine
- [x] Сборка не влияет на dev-запуск из venv — пути статики/иконки вынесены в `app/resources.py` (dev — рядом с пакетом, onefile — внутри `_MEIPASS`); 15 тестов проходят, dev-запуск не изменился

## Comments

- 2026-12-05: реализовано. Иконка exe-файла выводится из того же `app/assets/icon.png` на этапе сборки (PNG→ICO через PySide6 внутри spec; PyInstaller без Pillow не конвертирует сам). Сборка — отдельная команда, dev-запуск не задет. Вердикт пользователя — на запущенном exe (окно, трей, иконка панели задач, параметры/отправка/метки).
- Дополнение (2026-12-05, крах запуска у пользователя «Failed to execute script 'main'»): windowed-exe без консоли имеет `sys.stderr = None`, и старт падал дважды — (1) `logging_setup` делал `logger.add(sys.stderr)` → «Cannot log to objects of type NoneType» (фикс: консольный sink добавляется только если stderr есть; без него логгер молчит — логи в windowed-exe никуда не пишутся, осознанное следствие спеки); (2) форматтеры uvicorn автоопределяли цветность через `stderr.isatty()` → «Unable to configure formatter 'default'» (фикс: `use_colors=False` закреплён в `_uvicorn_logging()` для `uvicorn.Config`). Проверено запуском без консоли (Start-Process): диалогов нет, backend слушает, API и страница отвечают.
- Закрыт 2026-12-05 по вердикту пользователя после ручной проверки exe. Коммиты: `93c5b4c` реализация, `3102845` правки code-review, `65b8fa5` запуск windowed-exe без stderr.
