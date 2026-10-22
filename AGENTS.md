# AGENTS.md

## Entry point & run
- Normal: `python main.py`
- Headless (no display/audio): `python main.py --headless --frames N` (or `GAME_HEADLESS=1`). Uses SDL dummy drivers; `--frames` controls exit (defaults to ~600 if invalid).
- Import order matters for headless: SDL env vars must be set before `pygame.init()` (see `main.py:1-80`). Don't reorder.
- Deps: `requirements.txt` (pygame-ce). Use Python 3.12 (`.venv` created with `uv venv --python 3.12`); the uv-managed Python 3.15 is externally managed and has no pygame.

## Assets
- `assets.ensure_dirs()` (via `assets.py`) creates `animales/` and `mapas/` if missing. Run from repo root so relative paths resolve.
- Runtime assets live under `assets/`. `art.py`, `recortar_sheet.py`, `sprites.py`, `tiles.py` handle sheets/slicing/loading. Don't modify `preview_*.png` (reference only).
- Sprite customization (high-signal): game supports custom PNG sprites in `assets/animales/<animal>/` with direction/state subfolders. Order: `muerte > daño recibido > daño > caminar`. For horizontal, use only `derecha/` (flipped automatically for left); `izquierda/` overrides if present. Frames numbered `1.png,2,...` (sorted numerically). Read `assets/animales/_LEEME_PRIMERO.txt` for exact structure.

## Architecture
- `main.py` → `from game import Game; Game(headless, max_frames).run()` (`main.py:72-79`).
- `game.py` (34k): main loop, states (MENU, CHOOSE, LOBBY, PLAY, WIN, LOSE, PAUSE, SHOP, CRIADERO, HERRERIA), UI orchestration. Prefer reading targeted sections (world/entities/ui) over reading whole file.
- Core modules: `world.py` (map/world generation - connected rooms, BFS depth, boss), `entities.py` (Fighter, Player, Enemy, Ally, NPC, Projectile, Coin), `sprites.py` (sprite sheets/animations), `tiles.py` (tileset), `ui.py` (HUD/minimap), `settings.py` (balance/catalog), `assets.py` (custom asset loading).
- `__pycache__/` exists; generated, not source.

## Gameplay & data
- Animal catalog: `settings.ANIMALS` defines stats (hp/speed/damage/radius/reach/cooldown, ranged/proj_speed, shape/colors, desc). Enemy pools (e.g. `STREET_POOL`) control spawns; `GANG` = personajes jugables (`hombre`, `mujer`).
- Personaje jugable: la eleccion inicial (CHOOSE) son solo 2 humanos (`settings.HUMANS`). El humano **no puede dashear** (solo correr): `Player.dash_enabled = not is_human`. En el **lobby** siempre se usa el humano. En **PLAY**, mientras la sala tenga enemigos y quede algun aliado vivo, el jugador controla al **primer aliado vivo** (`Game.animal_form_active`/`refresh_player_form`) y aparece un `waiting_human` que camina hasta la puerta mas cercana y espera (`spawn_waiting_human`/`update_waiting_human`). Cuando la sala queda limpia (o mueren todos los aliados), el humano **retoma el control** en ese punto. El cambio de forma conserva las mejoras compradas (`Player.set_form`, `bonus_hp/bonus_damage/bonus_speed/bonus_dash`; `buy`/`buy_herreria` usan `Player.add_*`). Se refresca al entrar al lobby/incursion, al cambiar de sala, al capturar y cada frame en `update_play`.
- Flow: MENU → CHOOSE (pick starter) → LOBBY (hub) → PLAY (dungeon) → WIN/LOSE → back to LOBBY. `new_game(kind, seed)` starts a meta game (creates player, enters lobby); `enter_lobby()` / `enter_dungeon(seed)` switch mode. Gold, allies and player upgrades persist across runs (the player is NOT recreated on `enter_dungeon`). `restart_world()` keeps seed, `new_world()` reseeds.
- Lobby (hub): `world.make_lobby()` builds a room with service NPCs — criador (crianza), herrero (poderes), mercader (tienda), portero (modo aventura). Click a nearby NPC. `settings.NPCS` holds lobby NPCs; `settings.DUNGEON_NPCS` is the pool for adventure rooms (`world.spawn` uses it).
- World: `world.generate(num_rooms, seed)` produces rooms with depth; boss is `mastin` in deepest room. Seeded runs enable reproducible worlds.
- Crianza (Criadero): keeps both parents, child needs a free team slot; cost = `BREED_COST_BASE + BREED_COST_STEP*(gen-1)`. `entities.breed_allies`/`breed_preview` take the best of each parent's stats, apply `BREED_*_GAIN` + `BREED_VAR`, and can mutate. Allies carry `gen` (generation). Right-click a row to release an ally.
- Herreria: permanent player upgrades from `settings.HERRERO_ITEMS` (price scales with level). Player dash damage is per-instance (`Player.dash_damage`). El dash (SHIFT/RSHIFT/Q) solo funciona en forma animal: en el lobby (humano) `can_dash()` da False (`Game.try_dash`, `Player.can_dash`).
- Trampas: los `basurero` tienen `TRAP_CHANCE` de estar trampeados (`Obstacle.trapped`). Al romperse (`Game.trigger_trap`) hacen dano en area (`TRAP_RADIUS`/`TRAP_DAMAGE`) a jugador/aliados/enemigos y envenenan al jugador (`POISON_TIME`/`POISON_TICK`/`POISON_DAMAGE`), tickeado en `update_play`. El veneno usa `take_damage(..., ignore_invuln=True)` y puede re-aplicarse. Al entrar al lobby o a una incursion, `Player.full_heal()` cura **y revive** (limpia `dead`/`death_ticks`/veneno): sin eso el jugador quedaba `dead=True` y el dash y el veneno dejaban de funcionar.
- Jefe: `damage_reduction` escala con los aliados vivos (`BOSS_DR_PER_ALLY`, tope `BOSS_DR_MAX`=40%), se recalcula en `update_play` y `Fighter.take_damage` lo aplica (se "normaliza" al morir aliados). Ademas tiene un **salto anti-aliados** (`Enemy._pick_ally`/`_jump_land`): se eleva y cae sobre el aliado vivo mas debil (`BOSS_JUMP_*`), hace `BOSS_ALLY_DAMAGE_MULT`x de dano a los aliados y dano normal al jugador si lo alcanza. `Enemy.update` recibe `allies` desde `update_play`.
- Pausa de reaccion: al entrar a una sala `Game.grace_enemies()` pone `Enemy.grace = ENEMY_REACT_TIME` (0.8 s) a los enemigos vivos (jefe incluido). Mientras `grace > 0`, `Enemy.update` se queda quieto (sin perseguir ni atacar) y se dibuja un "!" encima. Se aplica en `enter_dungeon` y en `check_transition`.
- States/animation priority enforced by sprite loader (see sprite/asset docs). Capture/shop parameters live in `settings` (CAPTURE_RANGE, CAPTURE_HP_FRAC, SHOP_ITEMS, SHOP_RANGE, coin amounts).

## Gotchas & conventions
- No test runner detected (no `pytest.ini`, `test_*.py`, `tests/`). Don't assume `pytest`/`unittest` commands exist.
- No lint/typecheck/format/CI scripts detected. Don't guess commands (ruff/flake8/mypy/black) unless you find them. Ask before running non-obvious checks.
- Git repo present. No commit hooks/branch conventions to inherit.
- Pygame audio may fail silently: `pygame.mixer.init()` wrapped in `try/except` (`main.py:58-62`).
- Spanish comments are common. Don't add comments unless explicitly asked.
- Prefer executable sources of truth (scripts/config) over prose; if conflicting, trust code.
- `preview_*.png` files are reference only (don't modify).
- `assets/mapas/` may be empty; map customization depends on `DEV_MODE` and presence of files. Procedural generation is the default path.