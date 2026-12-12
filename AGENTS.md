# Feel Good

EMDR-тренажёр: настольное приложение (PySide6 + QtWebEngine) с FastAPI-бэкендом и мок-устройством.

## Running the app

Зависимости живут в `.venv` в корне репо; системный `python` их не имеет (упадёт на `loguru`). Запуск:

```bash
./.venv/Scripts/python.exe app/main.py
```

## Agent skills

### Issue tracker

Issues live as local markdown files under `.scratch/<feature-slug>/`. See `docs/agents/issue-tracker.md`.

### Triage labels

Default canonical triage labels (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context layout: `GLOSSARY.md` + `docs/adr/` at repo root. See `docs/agents/domain.md`.
