# AGENTS.md

## Entry point & run
- Normal: `python main.py`
- Headless (no display/audio): `python main.py --headless --frames N` (or `GAME_HEADLESS=1`). Uses SDL dummy drivers; `--frames` controls exit (defaults to ~600 if invalid).
- Import order matters for headless: SDL env vars must be set before `pygame.init()` (see `main.py:1-80`). Don't reorder.

## Assets
- `assets.ensure_dirs()` (via `assets.py`) creates `animales/` and `mapas/` if missing. Run from repo root so relative paths resolve.
- Runtime assets live under `assets/`. `art.py`, `recortar_sheet.py`, `sprites.py`, `tiles.py` handle sheets/slicing/loading. Don't modify `preview_*.png` (reference only).
- Sprite customization (high-signal): game supports custom PNG sprites in `assets/animales/<animal>/` with direction/state subfolders. Order: `muerte > daño recibido > daño > caminar`. For horizontal, use only `derecha/` (flipped automatically for left); `izquierda/` overrides if present. Frames numbered `1.png,2,...` (sorted numerically). Read `assets/animales/_LEEME_PRIMERO.txt` for exact structure.

## Architecture
- `main.py` → `from game import Game; Game(headless, max_frames).run()` (`main.py:72-79`).
- `game.py` (34k): main loop, states (MENU, CHOOSE, PLAY, WIN, LOSE, PAUSE, SHOP), UI orchestration. Prefer reading targeted sections (world/entities/ui) over reading whole file.
- Core modules: `world.py` (map/world generation - connected rooms, BFS depth, boss), `entities.py` (Fighter, Player, Enemy, Ally, NPC, Projectile, Coin), `sprites.py` (sprite sheets/animations), `tiles.py` (tileset), `ui.py` (HUD/minimap), `settings.py` (balance/catalog), `assets.py` (custom asset loading).
- `__pycache__/` exists; generated, not source.

## Gameplay & data
- Animal catalog: `settings.ANIMALS` defines stats (hp/speed/damage/radius/reach/cooldown, ranged/proj_speed, shape/colors, desc). Enemy pools (e.g. `STREET_POOL`) control spawns; `GANG` initial allies.
- World: `world.generate(num_rooms, seed)` produces rooms with depth; boss is `mastin` in deepest room. Start room always has mercader NPC. Seeded runs enable reproducible worlds (`start_run(kind, seed)`, `restart_world()` keeps seed, `new_world()` generates new seed).
- States/animation priority enforced by sprite loader (see sprite/asset docs). Capture/shop parameters live in `settings` (CAPTURE_RANGE, CAPTURE_HP_FRAC, SHOP_ITEMS, SHOP_RANGE, coin amounts).

## Gotchas & conventions
- No test runner detected (no `pytest.ini`, `test_*.py`, `tests/`). Don't assume `pytest`/`unittest` commands exist.
- No lint/typecheck/format/CI scripts detected. Don't guess commands (ruff/flake8/mypy/black) unless you find them. Ask before running non-obvious checks.
- Not a git repo (no `.git/`). No commit hooks/branch conventions to inherit.
- Pygame audio may fail silently: `pygame.mixer.init()` wrapped in `try/except` (`main.py:58-62`).
- Spanish comments are common. Don't add comments unless explicitly asked.
- Prefer executable sources of truth (scripts/config) over prose; if conflicting, trust code.
- `preview_*.png` files are reference only (don't modify).
- `assets/mapas/` may be empty; map customization depends on `DEV_MODE` and presence of files. Procedural generation is the default path.