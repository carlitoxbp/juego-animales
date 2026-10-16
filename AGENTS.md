# AGENTS.md

## Entry point & run
- Normal: `python main.py`
- Headless (no display/audio): `python main.py --headless --frames N` (or `GAME_HEADLESS=1`). Uses SDL dummy drivers; `--frames` controls exit (defaults to ~600 if invalid).
- Import order matters for headless: SDL env vars must be set before `pygame.init()` (see `main.py:1-80`). Don't reorder.

## Assets
- `assets.ensure_dirs()` (via `assets.py`) creates `animales/` and `mapas/` if missing. Run from repo root so relative paths resolve.
- Runtime assets live under `assets/`. `art.py`, `recortar_sheet.py`, `sprites.py`, `tiles.py` handle sheets/slicing/loading. Don't modify `preview_*.png` (reference only).

## Architecture
- `main.py` → `from game import Game; Game(headless, max_frames).run()` (`main.py:72-79`).
- `game.py` (34k): main loop, states, UI orchestration. Prefer reading targeted sections (world/entities/ui) over reading whole file.
- Core modules: `world.py` (map/world), `entities.py` (actors), `sprites.py` (sprite sheets/animations), `tiles.py` (tileset), `ui.py`, `settings.py`, `assets.py`.
- `__pycache__/` exists; generated, not source.

## Gotchas & conventions
- No test runner detected (no `pytest.ini`, `test_*.py`, `tests/`). Don't assume `pytest`/`unittest` commands exist.
- No lint/typecheck/format/CI scripts detected. Don't guess commands (ruff/flake8/mypy/black) unless you find them. Ask before running non-obvious checks.
- Not a git repo (no `.git/`). No commit hooks/branch conventions to inherit.
- Pygame audio may fail silently: `pygame.mixer.init()` is wrapped in `try/except` (`main.py:58-62`).
- Spanish comments are common. Don't add comments unless explicitly asked.
- Prefer executable sources of truth (scripts/config) over prose; if conflicting, trust code.