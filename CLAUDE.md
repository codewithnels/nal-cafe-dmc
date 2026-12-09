@AGENTS.md

## Notas solo para Claude Code
- Antes de terminar una tarea, ejecuta `poetry run ruff check . && poetry run pytest -q`.
- `.claude/settings.json` bloquea la lectura de `.env` y `data/`: no intentes saltarte ese bloqueo.
