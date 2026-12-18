# ============================================================================
# game.py - NUCLEO DEL JUEGO
# ----------------------------------------------------------------------------
# Contiene la clase Game, que maneja:
#   - Los estados: menu -> eleccion -> partida -> victoria/derrota
#   - El bucle principal (eventos -> update -> draw)
#   - Movimiento/ataque del jugador y el cambio de salas
#   - El dibujo de la sala, el HUD y las pantallas
# ============================================================================

import math
import random
import pygame
from settings import (
    WIDTH, HEIGHT, FPS, TITLE, BG, FLOOR, FLOOR_ALT, WALL, WALL_EDGE, DOOR, DOOR_DARK,
    TEXT, TEXT_DIM, WHITE, HP_BACK, HP_RED, HP_GREEN, HP_ALLY, GOLD, WALL_T, PLAY_RECT,
    ANIMALS, GANG, HUMANS, TEAM_MAX, CAPTURE_RANGE, CAPTURE_HP_FRAC,
    SHOP_ITEMS, SHOP_RANGE, COIN_MIN, COIN_MAX, BOSS_COINS,
    DASH_COOLDOWN, DASH_DAMAGE, DASH_KNOCK, DASH_REACH,
    THROW_MAX_STONES, THROW_MAX_STICKS, THROW_COOLDOWN, THROW_DROP_CHANCE,
    THROW_STONE_DAMAGE, THROW_STONE_SPEED, THROW_STONE_RADIUS, THROW_STONE_KNOCK,
    THROW_STICK_DAMAGE, THROW_STICK_SPEED, THROW_STICK_RADIUS, THROW_STICK_KNOCK,
    BOSS_SHOT_COLOR, BOSS_JUMP_RADIUS,
    HERRERO_ITEMS, BREED_COST_BASE, BREED_COST_STEP,
    TRAP_RADIUS, TRAP_DAMAGE, POISON_TIME, POISON_TICK, POISON_DAMAGE,
    BOSS_DR_PER_ALLY, BOSS_DR_MAX,
    ENEMY_REACT_TIME,
    DOOR_PEEK_DIST,
    CAM_ZOOM, CAM_ZOOM_PULSO, CAM_SMOOTH, CAM_TRANSITION,
)
import art
import world as worldmod
import ui
import sprites
import tiles
from entities import (Player, Enemy, Ally, Projectile, Coin, Obstacle, Pickup, Fighter,
                      clamp, dir_from_vec, breed_allies, breed_preview)

# --- Estados posibles del juego ---
MENU, CHOOSE, PLAY, WIN, LOSE, PAUSE, SHOP = "menu", "choose", "play", "win", "lose", "pause", "shop"
# --- Estados del HUB (lobby) y sus pantallas de servicio ---
LOBBY, CRIADERO, HERRERIA = "lobby", "criadero", "herreria"


# ============================================================================
# Game: clase principal del juego
# ============================================================================
class Game:
    # --- Crea la ventana (o un Surface si es headless) y prepara el bucle ---
    def __init__(self, headless=False, max_frames=None, seed=None):
        self.headless = headless
        if headless:
            self.screen = pygame.Surface((WIDTH, HEIGHT))
        else:
            self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
            pygame.display.set_caption(TITLE)
        self.clock = pygame.time.Clock()
        self.fonts = ui.Fonts()
        self.seed = seed
        self.max_frames = max_frames
        self.reset()

    # --- Vuelve todo al estado inicial (menu) ---
    def reset(self):
        self.state = MENU
        self.rooms = {}
        self.start = None
        self.current_seed = None
        self.player = None
        self.gold = 0
        self.shop_npc = None
        self.cur = None
        self.allies = []
        self.active_ally = 0        # indice del animal que usa el jugador
        self.waiting_human = None
        self._peek_bg = {}          # cache de fondos para la vista previa de puertas
        self.projectiles = []
        self.choose_index = 1
        self.captured = 0
        # --- HUB / lobby ---
        self.lobby = None
        self.breed_sel = []        # aliados elegidos como padres en el Criadero
        self.herrero_levels = {}   # nivel de cada mejora del HUMANO en el Herrero
        self.picker = None         # selector de objetivo para curar/mejorar
        self.shop_from = None      # estado al que volver al cerrar la tienda
        self.center_msg = ""
        self.center_msg_t = 0.0
        self.shake = 0.0
        self.transition_lock = 0.0
        self.time = 0.0
        self.msg = ""
        self.msg_t = 0.0
        # --- Camara (centro en coordenadas del mundo) ---
        self.cam_x = WIDTH / 2
        self.cam_y = HEIGHT / 2
        self.cam_zoom = CAM_ZOOM
        self.cam_from = None     # inicio de una transicion de camara
        self.cam_t = 0.0
        self.cam_dur = 0.0

    # --- Empieza una PARTIDA META nueva: crea al jugador y entra al LOBBY ---
    #     El oro, los aliados y las mejoras viven en el lobby y se conservan
    #     entre incursiones (cada vez que sales al modo aventura con el Portero).
    def new_game(self, kind, seed=None):
        if seed is not None:
            self.seed = seed
        self.player = Player(kind, WIDTH / 2, HEIGHT / 2)
        self.allies = []
        self.active_ally = 0
        self.projectiles = []
        self.captured = 0
        self.gold = 100
        self.herrero_levels = {}
        self.breed_sel = []
        self.picker = None
        self.enter_lobby()

    # --- Coloca a los aliados en circulo alrededor del jugador ---
    def _place_allies(self):
        p = self.player
        for k, a in enumerate(self.allies):
            ang = k / max(1, len(self.allies)) * math.tau
            a.x = p.x + math.cos(ang) * (a.radius + p.radius + 22)
            a.y = p.y + math.sin(ang) * (a.radius + p.radius + 22)
            a.clamp_room()

    # --- Pausa de reaccion: al entrar a una sala los enemigos (jefe incluido)
    #     se quedan quietos unos instantes para que el jugador pueda reaccionar.
    def grace_enemies(self):
        for e in self.cur.enemies:
            if e.alive:
                e.grace = ENEMY_REACT_TIME

    # --- Forma actual del jugador:
    #     LOBBY -> siempre el humano elegido.
    #     Incursion con enemigos -> el primer aliado vivo limpia la zona y el
    #     humano se va a esperar a la entrada (puerta mas cercana).
    #     Sala limpia (o sin animales) -> vuelve a ser el humano.
    #     Al cambiar de forma se conservan las mejoras compradas. ---
    def animal_form_active(self):
        return (self.state == PLAY and self.cur is not None
                and not self.cur.cleared
                and any(a.alive for a in self.allies))

    # --- Animal activo: el elegido con C / rueda (si sigue vivo) ---
    def active_animal(self):
        if not self.allies:
            return None
        if (self.active_ally < 0 or self.active_ally >= len(self.allies)
                or not self.allies[self.active_ally].alive):
            self.active_ally = next(
                (i for i, a in enumerate(self.allies) if a.alive), 0)
        a = self.allies[self.active_ally]
        return a if a.alive else None

    # --- Candidatos para curar/mejorar: el humano + cada animal vivo ---
    def upgrade_targets(self):
        p = self.player
        out = [(None, p.human_kind)]
        out.extend((a, a.kind) for a in self.allies if a.alive)
        return out

    def target_levels(self, ally):
        # Niveles del Herrero: el humano los guarda en el juego y cada animal
        # en su propia instancia (Ally.herreria).
        return ally.herreria if ally is not None else self.herrero_levels

    # --- Camara que sigue al personaje controlado (humano o animal) ---
    def cam_clamp(self):
        z = self.cam_zoom
        vw, vh = WIDTH / z, HEIGHT / z
        self.cam_x = (WIDTH / 2 if vw >= WIDTH
                      else max(vw / 2, min(WIDTH - vw / 2, self.cam_x)))
        self.cam_y = (HEIGHT / 2 if vh >= HEIGHT
                      else max(vh / 2, min(HEIGHT - vh / 2, self.cam_y)))

    # --- Centra la camara de golpe en el jugador (cambio de sala/lobby) ---
    def camera_snap(self):
        if self.player is None:
            return
        self.cam_x, self.cam_y = self.player.x, self.player.y
        self.cam_from = None
        self.cam_t = 0.0
        self.cam_dur = 0.0
        self.cam_zoom = CAM_ZOOM
        self.cam_clamp()

    # --- Transicion suave al cambiar de control (humano <-> animal) ---
    def camera_glide(self):
        if self.player is None:
            return
        self.cam_from = (self.cam_x, self.cam_y)
        self.cam_t = 0.0
        self.cam_dur = max(0.01, CAM_TRANSITION)
        self.cam_zoom = max(1.05, CAM_ZOOM - CAM_ZOOM_PULSO)

    def update_camera(self, dt):
        if self.player is None:
            return
        tx, ty = self.player.x, self.player.y
        if self.cam_from is not None and self.cam_dur > 0:
            self.cam_t = min(1.0, self.cam_t + dt / self.cam_dur)
            e = 1.0 - (1.0 - self.cam_t) ** 3     # ease-out cubic
            self.cam_x = self.cam_from[0] + (tx - self.cam_from[0]) * e
            self.cam_y = self.cam_from[1] + (ty - self.cam_from[1]) * e
            if self.cam_t >= 1.0:
                self.cam_from = None
                self.cam_dur = 0.0
        else:
            k = 1.0 - math.exp(-CAM_SMOOTH * dt)
            self.cam_x += (tx - self.cam_x) * k
            self.cam_y += (ty - self.cam_y) * k
        kz = 1.0 - math.exp(-CAM_SMOOTH * dt)
        self.cam_zoom += (CAM_ZOOM - self.cam_zoom) * kz
        self.cam_clamp()

    # --- Rectangulo visible de la sala (coordenadas del mundo) ---
    def camera_view(self):
        z = self.cam_zoom
        vw, vh = int(round(WIDTH / z)), int(round(HEIGHT / z))
        vw = max(1, min(WIDTH, vw))
        vh = max(1, min(HEIGHT, vh))
        x0 = max(0, min(WIDTH - vw, int(round(self.cam_x - vw / 2))))
        y0 = max(0, min(HEIGHT - vh, int(round(self.cam_y - vh / 2))))
        return x0, y0, vw, vh

    # --- Convierte una posicion de pantalla (mouse) a coordenadas del mundo ---
    def screen_to_world(self, pos):
        if self.state not in (PLAY, LOBBY):
            return pos
        x0, y0, vw, vh = self.camera_view()
        return (x0 + pos[0] * vw / WIDTH, y0 + pos[1] * vh / HEIGHT)

    # --- Dibuja la sala vista por la camara (con zoom) sobre la pantalla ---
    def blit_world_camera(self, s, layer, shake=(0, 0)):
        x0, y0, vw, vh = self.camera_view()
        crop = layer.subsurface(pygame.Rect(x0, y0, vw, vh))
        view = pygame.transform.smoothscale(crop, (WIDTH, HEIGHT))
        s.blit(view, shake)

    # --- Cambia de animal activo entre los aliados vivos (rueda / tecla C) ---
    def cycle_active_animal(self, step):
        alive = [i for i, a in enumerate(self.allies) if a.alive]
        if not alive:
            self.flash_msg("No tenes animales vivos" if self.allies
                           else "No tenes animales capturados")
            return
        cur = self.active_animal()
        if cur is not None:
            pos = (alive.index(self.active_ally) + step) % len(alive)
        else:
            pos = 0
        self.active_ally = alive[pos]
        a = self.allies[self.active_ally]
        self.refresh_player_form()
        self.set_center(f"Animal activo: {a.nombre} ({pos + 1}/{len(alive)})", 0.9)

    def refresh_player_form(self, force_human=False):
        p = self.player
        lead = None
        if not force_human and self.animal_form_active():
            lead = self.active_animal()
        was_animal = p.animal_form is not None
        old_animal = p.animal_form
        if lead is not None:
            p.sync_animal_form(lead)
            if old_animal is not None and old_animal is not lead and not old_animal.alive:
                self.set_center(
                    f"{old_animal.nombre} cayo. Ahora: {lead.nombre}", 1.5)
            self.spawn_waiting_human()
        elif was_animal:
            # El humano retoma el control conservando SU propia vida/mejoras
            p.set_human_form()
            if self.waiting_human is not None:
                if not force_human and self.state == PLAY:
                    # Reaparece donde estaba esperando
                    p.x, p.y = self.waiting_human.x, self.waiting_human.y
                    p.clamp_room()
                    self.transition_lock = 0.3   # no salir de la sala al reaparecer
                self.waiting_human = None
                if not force_human:
                    if self.cur is not None and self.cur.cleared:
                        self.flash_msg("Zona despejada: Parece seguro seguir")
                    else:
                        self.flash_msg("No te quedan animales: Oh no tendre que darle palazos XDD")
        elif self.waiting_human is not None:
            self.waiting_human = None
        # Cambio de control (humano <-> animal o entre animales): la camara
        # pasa suavemente de uno a otro en vez de saltar.
        if self.state == PLAY and p.animal_form is not old_animal:
            self.camera_glide()

    # --- El humano espera junto a la puerta mas cercana al jugador ---
    def nearest_door_spot(self):
        p = self.player
        best = None
        best_d = None
        for side in self.cur.neighbors:
            dr = pygame.Rect(worldmod.door_rect(side))
            d = math.hypot(dr.centerx - p.x, dr.centery - p.y)
            if best_d is None or d < best_d:
                best_d = d
                best = (side, dr)
        if best is None:
            return (p.x, p.y)
        side, dr = best
        cx, cy = dr.center
        # Un paso hacia adentro de la sala para no quedar sobre la pared
        if side == "norte":
            cy = dr.bottom + 26
        elif side == "sur":
            cy = dr.top - 26
        elif side == "oeste":
            cx = dr.right + 26
        else:
            cx = dr.left - 26
        return (cx, cy)

    def spawn_waiting_human(self):
        if self.waiting_human is not None:
            return
        p = self.player
        tx, ty = self.nearest_door_spot()
        dx, dy = tx - p.x, ty - p.y
        d = math.hypot(dx, dy) or 1.0
        # Arranca al lado del animal (para no dibujarse encima) y camina a la puerta
        off = min(20.0, d)
        h = Fighter(p.human_kind, p.x + dx / d * off, p.y + dy / d * off)
        h.walk_goal = (tx, ty)
        h.face_dir = "abajo"
        self.waiting_human = h

    def update_waiting_human(self, dt):
        h = self.waiting_human
        if h is None:
            return
        tx, ty = h.walk_goal
        dx, dy = tx - h.x, ty - h.y
        d = math.hypot(dx, dy)
        if d > 4:
            k = min(1.0, h.speed * dt / d)
            h.x += dx * k
            h.y += dy * k
            h.moving = True
            h.face_dir = dir_from_vec(dx, dy)
        else:
            h.moving = False
            h.face_dir = "abajo"
        h.tick_timers(dt)

    # --- Entra al LOBBY (hub): el jugador se cura y los aliados lo siguen ---
    def enter_lobby(self):
        self.lobby = worldmod.make_lobby()
        self.cur = self.lobby
        self.rooms = {}
        self.projectiles = []
        self.shop_npc = None
        p = self.player
        p.x, p.y = WIDTH / 2, HEIGHT / 2
        self.refresh_player_form(force_human=True)   # en el lobby siempre humano
        p.full_heal()                 # el humano descansa; los animales NO se curan
        p.vx = p.vy = 0.0
        self._place_allies()
        self.transition_lock = 0.3
        self.state = LOBBY
        self.camera_snap()
        self.flash_msg("Hablá con el Portero para iniciar la aventura")

    # --- Entra al MODO AVENTURA (dungeon): genera el mundo y baja al jugador ---
    #     Si se pasa "seed" (o se fijo en el constructor, para tests) se respeta.
    def enter_dungeon(self, seed=None):
        if seed is None:
            seed = self.seed if self.seed is not None else random.randrange(1, 2 ** 31)
        self.current_seed = seed
        self.rooms, self.start = worldmod.generate(num_rooms=7, seed=seed)
        self.cur = self.rooms[self.start]
        self.cur.spawn()
        self.grace_enemies()
        p = self.player
        p.x, p.y = WIDTH / 2, HEIGHT / 2 - 60
        self.refresh_player_form()   # en la incursion toma la forma de tu animal
        p.full_heal()                # solo se cura el humano; los animales conservan su vida
        # Piedras/palos se pierden al empezar una partida (dificil de farmear)
        p.stones = 0
        p.sticks = 0
        p.throw_cd = 0.0
        self.projectiles = []
        self.shop_npc = None
        self._place_allies()
        self.transition_lock = 0.3
        self.state = PLAY
        self.camera_snap()
        self.flash_msg("Encuentra al jefe y limpia la avenida")

    # --- Reinicia la incursion con la MISMA semilla (mismo mundo) ---
    def restart_world(self):
        self.enter_dungeon(seed=self.current_seed)

    # --- Genera un mundo NUEVO con otra semilla (cambia el mapa) ---
    def new_world(self):
        self.seed = None
        self.enter_dungeon()

    # --- Mensaje temporal (abajo de la pantalla) ---
    def flash_msg(self, m):
        self.msg = m
        self.msg_t = 2.6

    # --- Mensaje grande y centrado (ej: "Capturaste a...") ---
    def set_center(self, m, t=1.4):
        self.center_msg = m
        self.center_msg_t = t

    # --- Bucle principal: lee eventos, actualiza y dibuja cada cuadro ---
    def run(self):
        running = True
        frames = 0
        while running:
            dt = self.clock.tick(FPS) / 1000.0
            dt = min(dt, 0.05)
            frames += 1

            events = pygame.event.get()
            for e in events:
                if e.type == pygame.QUIT:
                    running = False
                self.on_event(e)

            if self.headless:
                self.autopilot()

            self.update(dt)
            self.draw()

            if self.max_frames is not None and frames >= self.max_frames:
                running = False
        pygame.quit()

    # --- Maneja cada evento (teclas y clics) segun el estado actual ---
    def on_event(self, e):
        if e.type == pygame.KEYDOWN:
            if self.state == MENU:
                if e.key in (pygame.K_RETURN, pygame.K_SPACE):
                    self.state = CHOOSE
            elif self.state == CHOOSE:
                opts = {pygame.K_1: 0, pygame.K_KP1: 0,
                        pygame.K_2: 1, pygame.K_KP2: 1}
                if e.key in opts and opts[e.key] < len(GANG):
                    self.new_game(GANG[opts[e.key]])
                elif e.key == pygame.K_ESCAPE:
                    self.state = MENU
            elif self.state in (WIN, LOSE):
                if e.key in (pygame.K_r, pygame.K_RETURN):
                    self.enter_lobby()   # volver al hub con lo ganado
                elif e.key == pygame.K_ESCAPE:
                    self.reset()
            elif self.state == LOBBY:
                if e.key == pygame.K_ESCAPE:
                    self.reset()
                elif e.key in (pygame.K_LSHIFT, pygame.K_RSHIFT, pygame.K_q):
                    self.try_dash()
                elif e.key == pygame.K_f:
                    self.try_throw()
                elif e.key == pygame.K_c:
                    self.cycle_active_animal(1)
            elif self.state == CRIADERO:
                if e.key == pygame.K_ESCAPE:
                    self.state = LOBBY
                    self.breed_sel = []
                elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    self.do_breed()
                elif e.key in (pygame.K_1, pygame.K_KP1):
                    self.criadero_toggle(0)
                elif e.key in (pygame.K_2, pygame.K_KP2):
                    self.criadero_toggle(1)
                elif e.key in (pygame.K_3, pygame.K_KP3):
                    self.criadero_toggle(2)
                elif e.key in (pygame.K_4, pygame.K_KP4):
                    self.criadero_toggle(3)
                elif e.key in (pygame.K_5, pygame.K_KP5):
                    self.criadero_toggle(4)
                elif e.key in (pygame.K_6, pygame.K_KP6):
                    self.criadero_toggle(5)
                elif e.key in (pygame.K_7, pygame.K_KP7):
                    self.criadero_toggle(6)
                elif e.key in (pygame.K_8, pygame.K_KP8):
                    self.criadero_toggle(7)
                elif e.key in (pygame.K_9, pygame.K_KP9):
                    self.criadero_toggle(8)
                elif e.key in (pygame.K_0, pygame.K_KP0):
                    self.criadero_toggle(9)
            elif self.state == HERRERIA:
                if self.picker is not None:
                    if e.key == pygame.K_ESCAPE:
                        self.picker = None
                    else:
                        pick = {pygame.K_1: 0, pygame.K_KP1: 0,
                                pygame.K_2: 1, pygame.K_KP2: 1,
                                pygame.K_3: 2, pygame.K_KP3: 2,
                                pygame.K_4: 3, pygame.K_KP4: 3,
                                pygame.K_5: 4, pygame.K_KP5: 4,
                                pygame.K_6: 5, pygame.K_KP6: 5,
                                pygame.K_7: 6, pygame.K_KP7: 6,
                                pygame.K_8: 7, pygame.K_KP8: 7,
                                pygame.K_9: 8, pygame.K_KP9: 8}.get(e.key)
                        if pick is not None:
                            self.picker_pick(pick)
                elif e.key == pygame.K_ESCAPE:
                    self.state = LOBBY
                elif e.key in (pygame.K_1, pygame.K_KP1):
                    self.buy_herreria(0)
                elif e.key in (pygame.K_2, pygame.K_KP2):
                    self.buy_herreria(1)
                elif e.key in (pygame.K_3, pygame.K_KP3):
                    self.buy_herreria(2)
                elif e.key in (pygame.K_4, pygame.K_KP4):
                    self.buy_herreria(3)
            elif self.state == PLAY:
                if e.key == pygame.K_e:
                    self.try_capture()
                elif e.key in (pygame.K_LSHIFT, pygame.K_RSHIFT, pygame.K_q):
                    self.try_dash()
                elif e.key == pygame.K_f:
                    self.try_throw()
                elif e.key == pygame.K_c:
                    self.cycle_active_animal(1)
                elif e.key == pygame.K_ESCAPE:
                    self.state = PAUSE
            elif self.state == PAUSE:
                if e.key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_p):
                    self.state = PLAY
                elif e.key == pygame.K_r:
                    self.restart_world()
                elif e.key == pygame.K_n:
                    self.new_world()
                elif e.key == pygame.K_l:
                    self.enter_lobby()
                elif e.key == pygame.K_m:
                    self.reset()
            elif self.state == SHOP:
                if self.picker is not None:
                    if e.key == pygame.K_ESCAPE:
                        self.picker = None
                    else:
                        pick = {pygame.K_1: 0, pygame.K_KP1: 0,
                                pygame.K_2: 1, pygame.K_KP2: 1,
                                pygame.K_3: 2, pygame.K_KP3: 2,
                                pygame.K_4: 3, pygame.K_KP4: 3,
                                pygame.K_5: 4, pygame.K_KP5: 4,
                                pygame.K_6: 5, pygame.K_KP6: 5,
                                pygame.K_7: 6, pygame.K_KP7: 6,
                                pygame.K_8: 7, pygame.K_KP8: 7,
                                pygame.K_9: 8, pygame.K_KP9: 8}.get(e.key)
                        if pick is not None:
                            self.picker_pick(pick)
                elif e.key == pygame.K_ESCAPE:
                    self.state = self.shop_from or PLAY
                elif e.key in (pygame.K_1, pygame.K_KP1):
                    self.buy(0)
                elif e.key in (pygame.K_2, pygame.K_KP2):
                    self.buy(1)
                elif e.key in (pygame.K_3, pygame.K_KP3):
                    self.buy(2)
                elif e.key in (pygame.K_4, pygame.K_KP4):
                    self.buy(3)

        if e.type == pygame.MOUSEWHEEL:
            if self.state in (PLAY, LOBBY) and e.y != 0:
                self.cycle_active_animal(-1 if e.y > 0 else 1)

        if e.type == pygame.MOUSEBUTTONDOWN:
            if e.button == 1:
                if self.state == CHOOSE:
                    idx = self.card_at(e.pos)
                    if idx is not None:
                        self.new_game(GANG[idx])
                elif self.state in (PLAY, LOBBY):
                    self.click_npc(e.pos)
                elif self.state == SHOP:
                    if self.picker is not None:
                        idx = self.picker_at(e.pos)
                        if idx is not None:
                            self.picker_pick(idx)
                    else:
                        idx = self.shop_item_at(e.pos)
                        if idx is not None:
                            self.buy(idx)
                elif self.state == CRIADERO:
                    self.criadero_click(e.pos)
                elif self.state == HERRERIA:
                    if self.picker is not None:
                        idx = self.picker_at(e.pos)
                        if idx is not None:
                            self.picker_pick(idx)
                    else:
                        idx = self.herreria_item_at(e.pos)
                        if idx is not None:
                            self.buy_herreria(idx)
            elif e.button == 3:
                if self.state == CRIADERO:
                    self.criadero_release(e.pos)
                elif self.state in (PLAY, LOBBY):
                    self.try_throw()

    # --- Clic en un NPC: abre tienda (mercader) o muestra su frase ---
    def click_npc(self, pos):
        p = self.player
        pos = self.screen_to_world(pos)   # la camara tiene zoom: pasar a mundo
        for n in self.cur.npcs:
            hit = pygame.Rect(0, 0, n.radius * 2 + 24, n.radius * 3 + 54)
            hit.center = (int(n.x), int(n.y) - 12)
            if hit.collidepoint(pos):
                if math.hypot(n.x - p.x, n.y - p.y) > SHOP_RANGE:
                    self.flash_msg("Acercate para hablar")
                    return
                if n.tienda:
                    self.shop_npc = n
                    self.shop_from = self.state
                    self.state = SHOP
                elif n.criador:
                    self.breed_sel = []
                    self.state = CRIADERO
                elif n.herrero:
                    self.state = HERRERIA
                elif n.portero:
                    self.enter_dungeon()
                else:
                    self.set_center(n.data.get("texto", "..."), 2.4)
                return

    # --- Abre el selector de objetivo (humano o un animal concreto) ---
    def open_picker(self, mode, idx):
        targets = self.upgrade_targets()
        self.picker = {"mode": mode, "item": idx, "targets": targets, "sel": 0}
        if len(targets) <= 1:
            self.picker_pick(0)
            self.picker = None

    def picker_rects(self):
        pk = self.picker
        if pk is None:
            return None, []
        n = len(pk["targets"])
        cols = 2 if n > 6 else 1
        rows = (n + cols - 1) // cols
        w = 760 if cols == 2 else 480
        h = 54 * rows + 132
        panel = pygame.Rect(0, 0, w, h)
        panel.center = (WIDTH // 2, HEIGHT // 2)
        gap = 12
        colw = (w - 48 - gap * (cols - 1)) // cols
        rects = []
        for i in range(n):
            col = i // rows
            row = i % rows
            rects.append(pygame.Rect(panel.x + 24 + col * (colw + gap),
                                     panel.y + 96 + row * 54, colw, 46))
        return panel, rects

    def picker_at(self, pos):
        _, rects = self.picker_rects()
        for i, r in enumerate(rects):
            if r.collidepoint(pos):
                return i
        return None

    def picker_pick(self, pos):
        pk = self.picker
        if pk is None:
            return
        targets = pk["targets"]
        if pos < 0 or pos >= len(targets):
            return
        ally, kind = targets[pos]
        if pk["mode"] == "shop":
            item = SHOP_ITEMS[pk["item"]]
            price = item["precio"]
        else:
            item = HERRERO_ITEMS[pk["item"]]
            price = self.herrero_price(pk["item"], ally)
        if self.gold < price:
            self.flash_msg("No te alcanza el oro")
            return
        if not self.apply_purchase(pk["mode"], item, ally, kind):
            return
        self.gold -= price
        if pk["mode"] == "herreria":
            levels = self.target_levels(ally)
            key = item["key"]
            levels[key] = levels.get(key, 0) + 1
            self.set_center(
                f"{ANIMALS[kind]['nombre']}: {item['label']} "
                f"(Nv {levels[key]})", 1.4)
        else:
            self.set_center(
                f"Compraste {item['label']} para {ANIMALS[kind]['nombre']}!", 1.2)
        self.picker = None
        self.refresh_player_form()

    def apply_purchase(self, mode, item, ally, kind):
        key = item["key"]
        p = self.player
        # --- Humano: mejora su propia forma (vida/mejoras en Player) ---
        if ally is None:
            if key == "cura":
                st = p.form(kind)
                maxhp = float(ANIMALS[kind]["hp"]) + st["bonus_hp"]
                if st["hp"] >= maxhp:
                    self.flash_msg(f"{ANIMALS[kind]['nombre']} ya tiene la vida al maximo")
                    return False
                st["hp"] = maxhp
                if p.is_human:
                    p.hp = p.max_hp
                return True
            if key in ("vida", "hp"):
                p.add_max_hp(25 if mode == "shop" else item["amount"], kind)
                return True
            if key == "danio":
                p.add_damage(2 if mode == "shop" else item["amount"], kind)
                return True
            if key == "vel":
                p.add_speed(18 if mode == "shop" else item["amount"], kind)
                return True
            if key == "dash":
                p.add_dash_damage(item["amount"], kind)
                return True
            return False
        # --- Animal: se modifica SU instancia (Ally) ---
        if key == "cura":
            if ally.hp >= ally.max_hp:
                self.flash_msg(f"{ANIMALS[ally.kind]['nombre']} ya tiene la vida al maximo")
                return False
            ally.hp = ally.max_hp
            return True
        if key in ("vida", "hp"):
            ally.add_max_hp(25 if mode == "shop" else item["amount"])
            return True
        if key == "danio":
            ally.add_damage(2 if mode == "shop" else item["amount"])
            return True
        if key == "vel":
            ally.add_speed(18 if mode == "shop" else item["amount"])
            return True
        if key == "dash":
            ally.add_dash_damage(item["amount"])
            return True
        return False

    # --- Compra un item de la tienda (por indice) ---
    def buy(self, idx):
        if idx < 0 or idx >= len(SHOP_ITEMS):
            return
        self.open_picker("shop", idx)

    # --- Rectangulos de los items de la tienda ---
    def shop_rects(self):
        w = 500
        x = WIDTH // 2 - w // 2
        y0 = HEIGHT // 2 - 120
        return [pygame.Rect(x, y0 + i * 66, w, 58) for i in range(len(SHOP_ITEMS))]

    def shop_item_at(self, pos):
        for i, r in enumerate(self.shop_rects()):
            if r.collidepoint(pos):
                return i
        return None

    # ========================================================================
    # CRIADERO (crianza): combina 2 aliados y crea una cria mejorada.
    # ========================================================================

    # --- Coste de criar segun la generacion de los padres ---
    def breed_cost(self, a, b):
        gen = max(getattr(a, "gen", 1), getattr(b, "gen", 1))
        return BREED_COST_BASE + BREED_COST_STEP * (gen - 1)

    # --- Alterna la seleccion de un aliado como padre (por indice) ---
    def criadero_toggle(self, idx):
        if idx < 0 or idx >= len(self.allies):
            return
        a = self.allies[idx]
        if a in self.breed_sel:
            self.breed_sel.remove(a)
        elif len(self.breed_sel) < 2:
            self.breed_sel.append(a)
        else:
            self.breed_sel.pop(0)      # reemplaza al primero
            self.breed_sel.append(a)

    # --- Clic en el panel del Criadero: filas (padres) o boton CRIAR ---
    def criadero_click(self, pos):
        if self.criadero_breed_rect().collidepoint(pos):
            self.do_breed()
            return
        for i, r in enumerate(self.criadero_row_rects()):
            if r.collidepoint(pos):
                self.criadero_toggle(i)
                return

    # --- Clic derecho en una fila: liberar a ese aliado (deja el hueco) ---
    def criadero_release(self, pos):
        for i, r in enumerate(self.criadero_row_rects()):
            if r.collidepoint(pos):
                a = self.allies[i]
                if a in self.breed_sel:
                    self.breed_sel.remove(a)
                self.allies.remove(a)
                self.flash_msg(f"Liberaste a {a.nombre}")
                self._place_allies()
                return

    # --- Ejecuta la crianza de los dos padres seleccionados ---
    def do_breed(self):
        if len(self.breed_sel) != 2:
            self.flash_msg("Elegi dos padres (clic o teclas 1-9, 0)")
            return
        if len(self.allies) >= TEAM_MAX:
            self.flash_msg("Equipo lleno: libera un animal (clic derecho) para criar")
            return
        cost = self.breed_cost(self.breed_sel[0], self.breed_sel[1])
        if self.gold < cost:
            self.flash_msg("No te alcanza el oro para criar")
            return
        child = breed_allies(self.breed_sel[0], self.breed_sel[1])
        # La cria aparece al lado del jugador
        child.x = self.player.x + random.uniform(-40, 40)
        child.y = self.player.y + random.uniform(30, 60)
        child.clamp_room()
        self.allies.append(child)
        self.gold -= cost
        self.breed_sel = []
        extra = "  ¡MUTACION!" if getattr(child, "mutated", False) else ""
        self.set_center(f"Nacio una cria Gen {child.gen}!{extra}", 1.8)

    # --- Rectangulos de las filas de padres en el Criadero ---
    def criadero_row_rects(self):
        p = self.criadero_panel()
        left = p.x + 24
        top = p.y + 132
        cw = (p.width - 48 - 24) // 2
        rh = 44
        gap = 10
        rects = []
        for i in range(len(self.allies)):
            col = i // 5
            row = i % 5
            rects.append(pygame.Rect(left + col * (cw + 24), top + row * (rh + gap), cw, rh))
        return rects

    def criadero_panel(self):
        r = pygame.Rect(0, 0, 800, 560)
        r.center = (WIDTH // 2, HEIGHT // 2)
        return r

    def criadero_breed_rect(self):
        r = pygame.Rect(0, 0, 260, 52)
        r.center = (WIDTH // 2, self.criadero_panel().bottom - 40)
        return r

    # ========================================================================
    # HERRERIA (poderes): mejoras permanentes del jugador, coste creciente.
    # ========================================================================
    def herrero_price(self, idx, ally=None):
        item = HERRERO_ITEMS[idx]
        level = self.target_levels(ally).get(item["key"], 0)
        return item["base"] + item["step"] * level

    def herrero_rects(self):
        w = 560
        x = WIDTH // 2 - w // 2
        y0 = HEIGHT // 2 - 120
        return [pygame.Rect(x, y0 + i * 72, w, 64) for i in range(len(HERRERO_ITEMS))]

    def herreria_item_at(self, pos):
        for i, r in enumerate(self.herrero_rects()):
            if r.collidepoint(pos):
                return i
        return None

    def buy_herreria(self, idx):
        if idx < 0 or idx >= len(HERRERO_ITEMS):
            return
        self.open_picker("herreria", idx)

    # --- Rectangulos de las cartas de seleccion (una por personaje de GANG) ---
    def card_rects(self):
        cw, ch = 250, 300
        gap = 30
        n = len(GANG)
        total = cw * n + gap * (n - 1)
        x0 = (WIDTH - total) // 2
        y0 = (HEIGHT - ch) // 2 + 20
        return [pygame.Rect(x0 + i * (cw + gap), y0, cw, ch) for i in range(n)]

    # --- Cual carta se clickeo (o None) ---
    def card_at(self, pos):
        for i, r in enumerate(self.card_rects()):
            if r.collidepoint(pos):
                return i
        return None

    # --- "Piloto automatico" para el modo headless (tests) ---
    def autopilot(self):
        if self.state == MENU:
            self.state = CHOOSE
        elif self.state == CHOOSE:
            self.new_game(GANG[1])
        elif self.state == LOBBY:
            self.enter_dungeon()

    # --- Direccion de movimiento: teclado (WASD/flechas) o aleatoria en headless ---
    def movement(self):
        if self.headless:
            return (random.choice([-1, 0, 1]), random.choice([-1, 0, 1]))
        keys = pygame.key.get_pressed()
        # dx: A/D o izquierda/derecha ; dy: W/S o arriba/abajo
        dx = (1 if keys[pygame.K_d] or keys[pygame.K_RIGHT] else 0) - (1 if keys[pygame.K_a] or keys[pygame.K_LEFT] else 0)
        dy = (1 if keys[pygame.K_s] or keys[pygame.K_DOWN] else 0) - (1 if keys[pygame.K_w] or keys[pygame.K_UP] else 0)
        return dx, dy

    # --- True si se esta atacando (clic izquierdo o ESPACIO) ---
    def attack_pressed(self):
        if self.headless:
            return random.random() < 0.35
        mouse = pygame.mouse.get_pressed()
        keys = pygame.key.get_pressed()
        return mouse[0] or keys[pygame.K_SPACE]

    # --- Posicion del mouse para apuntar (None en headless) ---
    def aim_pos(self):
        if self.headless:
            return None
        return self.screen_to_world(pygame.mouse.get_pos())

    # --- Update general: avanza temporizadores y, si toca, la partida ---
    def update(self, dt):
        self.time += dt
        if self.msg_t > 0:
            self.msg_t -= dt
        if self.center_msg_t > 0:
            self.center_msg_t -= dt
        if self.shake > 0:
            self.shake = max(0.0, self.shake - dt * 3.5)
        if self.transition_lock > 0:
            self.transition_lock = max(0.0, self.transition_lock - dt)
        if self.state == PLAY:
            self.update_play(dt)
        elif self.state == LOBBY:
            self.update_lobby(dt)
        if self.state in (PLAY, LOBBY):
            self.update_camera(dt)

    # --- Update del LOBBY: solo el jugador, los aliados y los NPCs se mueven ---
    def update_lobby(self, dt):
        p = self.player
        dx, dy = self.movement()
        p.handle_input(dt, dx, dy, self.aim_pos())
        p.tick_timers(dt)
        for n in self.cur.npcs:
            n.update(dt)
        for a in self.allies:
            if a.alive:
                a.update(dt, p, [], self.projectiles)
        self.separate_all()

    # --- Update de la partida: jugador, enemigos, aliados y proyectiles ---
    def update_play(self, dt):
        p = self.player
        self.refresh_player_form()   # si muere/cambia el lider, cambia la forma
        self.update_waiting_human(dt)
        dx, dy = self.movement()
        p.handle_input(dt, dx, dy, self.aim_pos())
        p.tick_timers(dt)

        # --- Veneno: quita vida poco a poco durante POISON_TIME ---
        if p.poison_t > 0:
            p.poison_t = max(0.0, p.poison_t - dt)
            p.poison_acc += dt
            while p.poison_acc >= POISON_TICK:
                p.poison_acc -= POISON_TICK
                p.take_damage(POISON_DAMAGE, ignore_invuln=True)
            if p.poison_t <= 0.0:
                p.poison_acc = 0.0      # limpia el resto para el proximo veneno

        # --- Reduccion de dano del jefe: sube con tus aliados vivos (max 40%) ---
        n_allies = sum(1 for a in self.allies if a.alive)
        boss_dr = min(BOSS_DR_MAX, BOSS_DR_PER_ALLY * n_allies)
        for e in self.cur.enemies:
            if e.boss:
                e.damage_reduction = boss_dr

        if self.headless and p.can_dash() and random.random() < 0.01:
            self.try_dash()
        if p.dash_t > 0:
            self.dash_hit()

        if self.attack_pressed() and p.can_attack():
            self.player_attack()

        for e in self.cur.enemies:
            if e.alive:
                e.update(dt, p, self.projectiles, self.allies)

        for a in self.allies:
            if a.alive:
                a.update(dt, p, self.cur.enemies, self.projectiles)

        # NPCs
        for n in self.cur.npcs:
            n.update(dt)

        # Obstaculos (parpadeo/temblor al recibir dano)
        for o in self.cur.obstacles:
            o.tick_timers(dt)

        # Monedas (recogida y movimiento con iman)
        for c in self.cur.coins:
            c.update(dt, p)
            if c.dead:
                self.gold += c.value
                if self.gold % 5 == 0 and self.gold > 0 and not self.headless:
                    pass
                self.flash_msg(f"+{c.value} oro")
        self.cur.coins = [c for c in self.cur.coins if not c.dead]

        # Piedras/palos: SOLO el humano puede recogerlos (compensacion por no tener dash)
        for it in self.cur.pickups:
            it.update(dt)
            if not it.dead and p.animal_form is None and p.is_human:
                if math.hypot(p.x - it.x, p.y - it.y) < p.radius + it.radius:
                    if p.add_throwable(it.kind):
                        it.dead = True
                        self.flash_msg(
                            f"Recogiste {it.nombre.lower()}  [piedras {p.stones}/{THROW_MAX_STONES} | palos {p.sticks}/{THROW_MAX_STICKS}]")
        self.cur.pickups = [it for it in self.cur.pickups if not it.dead]

        self.separate_all()

        for pr in self.projectiles:
            pr.update(dt)
        self.resolve_projectiles()
        self.projectiles = [pr for pr in self.projectiles if not pr.dead]

        self.cur.refresh()
        if self.cur.cleared:
            self.refresh_player_form()   # zona limpia: el humano retoma el control

        # --- La sala vecina se genera al asomarse, para verla antes de cruzar ---
        if self.cur.cleared and self.rooms:
            side = self.peek_door()
            nb = self.cur.neighbors.get(side) if side else None
            if nb in self.rooms:
                self.rooms[nb].spawn()

        # --- Quita los cuerpos tras un momento (ya se vio la animacion de muerte) ---
        now = pygame.time.get_ticks()
        # Al morir, los enemigos sueltan monedas (una sola vez)
        for e in list(self.cur.enemies):
            if e.dead and not getattr(e, "coin_dropped", False):
                e.coin_dropped = True
                count = BOSS_COINS if getattr(e, "boss", False) else random.randint(COIN_MIN, COIN_MAX)
                for _ in range(count):
                    cx = e.x + random.uniform(-10, 10)
                    cy = e.y + random.uniform(-10, 10)
                    self.cur.coins.append(Coin(cx, cy, 1))
        self.cur.enemies = [e for e in self.cur.enemies
                            if e.alive or (e.death_ticks and now - e.death_ticks < 900)]
        # Al destruirse, los obstaculos sueltan monedas (una sola vez)
        for o in list(self.cur.obstacles):
            if o.dead and not o.coin_dropped:
                o.coin_dropped = True
                count = random.randint(o.coin_min, o.coin_max)
                for _ in range(count):
                    cx = o.x + random.uniform(-12, 12)
                    cy = o.y + random.uniform(-12, 12)
                    self.cur.coins.append(Coin(cx, cy, 1))
                msg = f"¡{o.nombre} rota! +{count} oro"
                # Piedras/palos: SOLO salen (con poca probabilidad) de cajas o basureros.
                # El humano los recoge para lanzarlos (compensacion por no tener dash).
                if o.kind in ("caja", "basurero") and random.random() < THROW_DROP_CHANCE:
                    kind = random.choice(("piedra", "palo"))
                    px = o.x + random.uniform(-8, 8)
                    py = o.y + random.uniform(-8, 8)
                    self.cur.pickups.append(Pickup(kind, px, py))
                    msg += f"  ·  cayó {'una piedra' if kind == 'piedra' else 'un palo'}"
                self.flash_msg(msg)
                if getattr(o, "trapped", False):
                    self.trigger_trap(o)
        # Se queda un momento hecho astillas y luego desaparece
        self.cur.obstacles = [o for o in self.cur.obstacles
                              if o.alive or (o.death_ticks and now - o.death_ticks < 500)]
        self.allies = [a for a in self.allies
                       if a.alive or (a.death_ticks and now - a.death_ticks < 900)]

        # --- Vida compartida con el animal que controlamos (su cuerpo tambien
        #     puede recibir dano) ---
        if p.animal_form is not None:
            p.hp = max(0.0, min(p.max_hp, p.animal_form.hp))
        if p.hp <= 0:
            self.handle_player_down()
            if self.state == LOSE:
                return

        if not self.cur.cleared and not self.cur.start:
            pass
        self.check_transition()

        if self.cur.boss and self.cur.spawned and self.cur.cleared:
            self.state = WIN
            return

    # --- El jugador cayo: si era un animal, pasamos al siguiente; si no,
    #     al humano. Solo se pierde cuando cae el humano. ---
    def handle_player_down(self):
        p = self.player
        ally = p.animal_form
        if ally is None:
            self.state = LOSE
            return
        # El animal que controlabamos muere de verdad: se consume y se quita
        ally.hp = 0.0
        ally.dead = True
        if ally.death_ticks is None:
            ally.death_ticks = pygame.time.get_ticks()
        p.animal_form = None
        p.dead = False
        p.death_ticks = None
        alive = [i for i, a in enumerate(self.allies) if a.alive]
        if alive:
            # Pasa al siguiente animal vivo (el que sigue al que cayo)
            try:
                cur = self.allies.index(ally)
            except ValueError:
                cur = -1
            nxt = next((i for i in alive if i > cur), alive[0])
            self.active_ally = nxt
            self.set_center(
                f"{ANIMALS[ally.kind]['nombre']} cayo. Ahora: {self.allies[nxt].nombre}",
                1.5)
            self.refresh_player_form()
        else:
            # No quedan animales: el humano toma el control donde esperaba
            p.set_human_form()
            if self.waiting_human is not None:
                p.x, p.y = self.waiting_human.x, self.waiting_human.y
                p.clamp_room()
                self.transition_lock = 0.3
            p.invuln = max(p.invuln, 1.2)
            self.waiting_human = None
            self.camera_glide()   # la camara pasa del animal al humano
            self.set_center("No te quedan animales. Controlas al humano.", 1.6)
            if p.hp <= 0:
                self.state = LOSE

    # --- Evita que los cuerpos se superpongan (empuje mutuo) ---
    def separate_all(self):
        p = self.player
        obs = [o for o in self.cur.obstacles if o.alive]
        bodies = [p] + [a for a in self.allies if a.alive] + self.cur.living()
        for i in range(len(bodies)):
            for j in range(i + 1, len(bodies)):
                a, b = bodies[i], bodies[j]
                dx = b.x - a.x
                dy = b.y - a.y
                d = math.hypot(dx, dy)
                md = a.radius + b.radius
                if d == 0:                 # exactamente encimados: separa en X
                    dx, dy, d = 1.0, 0.0, 1.0
                if d < md:
                    a_is_p = a is p
                    b_is_p = b is p
                    if a_is_p or b_is_p:
                        # El JUGADOR tiene prioridad: no se lo empuja nunca.
                        # El otro (aliado/enemigo) se aparta del todo, asi el
                        # jugador siempre puede moverse aunque este rodeado.
                        if a is p:
                            b.x += dx / d * (md - d)
                            b.y += dy / d * (md - d)
                            b.clamp_room()
                        else:
                            a.x -= dx / d * (md - d)
                            a.y -= dy / d * (md - d)
                            a.clamp_room()
                    else:
                        push = (md - d) / d * 0.5
                        a.x -= dx * push
                        a.y -= dy * push
                        b.x += dx * push
                        b.y += dy * push
                        a.clamp_room()
                        b.clamp_room()
        # Obstaculos: son estaticos, empujan a todos menos a si mismos.
        # Con el jugador tambien colisiona (es una pared; no se lo prioriza).
        for o in obs:
            for b in bodies:
                dx = b.x - o.x
                dy = b.y - o.y
                d = math.hypot(dx, dy)
                md = o.radius + b.radius
                if d == 0:
                    dx, dy, d = 1.0, 0.0, 1.0
                if d < md:
                    push = md - d
                    b.x += dx / d * push
                    b.y += dy / d * push
                    b.clamp_room()

    # --- Habilidad de dash: embestida con dano e invulnerabilidad breve ---
    def try_dash(self):
        p = self.player
        # Se puede dashear en la aventura y tambien en el lobby (hub)
        if self.state not in (PLAY, LOBBY) or p is None or not p.can_dash():
            return
        dx, dy = self.movement()
        p.start_dash(dx, dy)
        self.shake = min(0.5, self.shake + 0.06)

    # --- Durante el dash: golpea a todo lo que toque (una sola vez por dash) ---
    def dash_hit(self):
        p = self.player
        hit = False
        targets = self.cur.living() + [o for o in self.cur.obstacles if o.alive]
        for t in targets:
            if not t.alive or getattr(t, "_dash_mark", None) == p.dash_seq:
                continue
            dx = t.x - p.x
            dy = t.y - p.y
            reach = p.radius + DASH_REACH + t.radius
            if dx * dx + dy * dy <= reach * reach:
                t.take_damage(p.dash_damage)
                t._dash_mark = p.dash_seq
                ang = math.atan2(dy, dx)
                t.knock_x = math.cos(ang) * DASH_KNOCK
                t.knock_y = math.sin(ang) * DASH_KNOCK
                hit = True
        if hit:
            self.shake = min(0.5, self.shake + 0.2)

    # --- Ataque del jugador: proyectil si es "ranged", si no golpe melee ---
    def player_attack(self):
        p = self.player
        p.start_attack()
        if p.ranged:
            ang = p.facing + random.uniform(-0.04, 0.04)
            self.projectiles.append(Projectile(p.x, p.y, ang, p.proj_speed, p.damage, "player", p.accent))
        else:
            targets = self.cur.living() + [o for o in self.cur.obstacles if o.alive]
            self.melee_hit(p, targets, p.damage, 1.05)

    # --- Lanzar piedra/palo (solo el humano, compensacion por no tener dash) ---
    def try_throw(self):
        p = self.player
        if self.state not in (PLAY, LOBBY) or p is None or p.dead:
            return
        if p.animal_form is not None or not p.is_human:
            return
        if p.throw_cd > 0:
            return
        kind = p.take_throwable()
        if kind is None:
            self.flash_msg("Sin piedras/palos. Rompe cajas o basureros.")
            return
        aim = self.aim_pos()
        ang = p.facing if aim is None else math.atan2(aim[1] - p.y, aim[0] - p.x)
        if kind == "piedra":
            pr = Projectile(p.x, p.y, ang, THROW_STONE_SPEED, THROW_STONE_DAMAGE,
                            "player", (170, 168, 160),
                            kind="piedra", radius=THROW_STONE_RADIUS,
                            life=1.2, knock=THROW_STONE_KNOCK)
        else:
            pr = Projectile(p.x, p.y, ang, THROW_STICK_SPEED, THROW_STICK_DAMAGE,
                            "player", (150, 110, 68),
                            kind="palo", radius=THROW_STICK_RADIUS,
                            life=1.1, knock=THROW_STICK_KNOCK)
            pr.spin = 14.0
        self.projectiles.append(pr)
        p.throw_cd = THROW_COOLDOWN
        p.anim = 0.16
        p.anim_phase = 0.0
        self.flash_msg(f"Lanzaste {('una piedra' if kind == 'piedra' else 'un palo')} (-1)")

    # --- Golpe cuerpo a cuerpo: golpea a los objetivos dentro del alcance
    #     y dentro de un arco de ataque alrededor de "facing" ---
    def melee_hit(self, attacker, targets, damage, arc):
        hit = False
        for t in targets:
            if not t.alive:
                continue
            dx = t.x - attacker.x
            dy = t.y - attacker.y
            d = math.hypot(dx, dy)
            if d <= attacker.reach + t.radius:
                ang = math.atan2(dy, dx)
                diff = abs((ang - attacker.facing + math.pi) % (2 * math.pi) - math.pi)
                if diff <= arc:
                    t.take_damage(damage)
                    t.knock_x = math.cos(attacker.facing) * 140
                    t.knock_y = math.sin(attacker.facing) * 140
                    hit = True
        if hit:
            self.shake = min(0.5, self.shake + 0.18)

    # --- Colisiones de proyectiles contra el equipo contrario ---
    def resolve_projectiles(self):
        for pr in self.projectiles:
            if pr.dead:
                continue
            if pr.team in ("player", "ally"):
                targets = self.cur.living() + [o for o in self.cur.obstacles if o.alive]
            else:
                targets = [self.player] + [a for a in self.allies if a.alive] \
                          + [o for o in self.cur.obstacles if o.alive]
            for t in targets:
                if not t.alive:
                    continue
                if (pr.x - t.x) ** 2 + (pr.y - t.y) ** 2 <= (pr.radius + t.radius) ** 2:
                    t.take_damage(pr.damage)
                    knock = getattr(pr, "knock", 0.0)
                    if knock:
                        ang = math.atan2(t.y - pr.y, t.x - pr.x)
                        t.knock_x = math.cos(ang) * knock
                        t.knock_y = math.sin(ang) * knock
                    pr.dead = True
                    if pr.team == "enemy":
                        self.shake = min(0.5, self.shake + 0.2)
                    break

    # --- Trampa del basurero: gas toxico que daña y envenena a quien este cerca ---
    def trigger_trap(self, o):
        p = self.player
        # Golpe pequeño a los cuerpos cercanos (jugador, aliados y enemigos)
        bodies = [p] + [a for a in self.allies if a.alive] + self.cur.living()
        for b in bodies:
            reach = TRAP_RADIUS + b.radius
            if (b.x - o.x) ** 2 + (b.y - o.y) ** 2 <= reach * reach:
                b.take_damage(TRAP_DAMAGE, ignore_invuln=True)
        # El jugador, si esta dentro, ademas queda envenenado unos segundos
        reach = TRAP_RADIUS + p.radius
        if (p.x - o.x) ** 2 + (p.y - o.y) ** 2 <= reach * reach:
            p.poison_t = POISON_TIME
            p.poison_acc = 0.0
            self.set_center("¡Trampa! Gas toxico: estas envenenado", 1.6)
        else:
            self.set_center("¡Trampa! Gas toxico", 1.2)
        self.shake = min(0.5, self.shake + 0.2)

    # --- Cambio de sala al pisar una puerta (solo si la sala esta limpia) ---
    def check_transition(self):
        p = self.player
        if not self.cur.cleared:
            return
        # Pequeña espera tras entrar: evita re-disparar la transicion en el acto
        if self.transition_lock > 0:
            return
        for side, nb in self.cur.neighbors.items():
            dr = worldmod.door_rect(side)
            rect = pygame.Rect(dr)
            if rect.collidepoint(p.x, p.y):
                self.cur = self.rooms[nb]
                self.cur.spawn()
                self.grace_enemies()
                ex, ey = worldmod.spawn_pos_for_entry(worldmod.OPP[side])
                p.x, p.y = ex, ey
                self.projectiles = []
                self.allies = [a for a in self.allies if a.alive]
                # Coloca a los aliados en circulo alrededor del jugador (sin
                # amontonarlos encima, que lo tapaban y no lo dejaban mover).
                for k, a in enumerate(self.allies):
                    ang = k / max(1, len(self.allies)) * math.tau
                    a.x = p.x + math.cos(ang) * (a.radius + p.radius + 22)
                    a.y = p.y + math.sin(ang) * (a.radius + p.radius + 22)
                    a.clamp_room()
                self.transition_lock = 0.3
                self.camera_snap()          # nueva sala: camara en la entrada
                self.refresh_player_form()   # sala nueva: el animal entra a limpiar
                self.flash_msg(f"Sala  ·  Guardias: {len(self.cur.living())}")
                if self.cur.start:
                    self.flash_msg("Zona segura")
                return

    # --- Capturar a un enemigo debilitado y sumarlo como aliado ---
    def try_capture(self):
        p = self.player
        if len(self.allies) >= TEAM_MAX:
            self.flash_msg("Tu equipo esta lleno")
            return
        best = None
        best_d = CAPTURE_RANGE
        for e in self.cur.enemies:
            if not e.alive:
                continue
            if e.hp > e.max_hp * CAPTURE_HP_FRAC:
                continue
            d = math.hypot(e.x - p.x, e.y - p.y)
            if d < best_d and not e.boss:
                best_d = d
                best = e
        if best is None:
            self.flash_msg("Acercate a un rival debilitado (barra roja baja)")
            return
        best.dead = True
        best.hp = 0
        # El capturado se retira de la sala: no debe mostrar animacion de muerte
        if best in self.cur.enemies:
            self.cur.enemies.remove(best)
        buddy = Ally(best.kind, best.x, best.y)
        self.allies.append(buddy)
        self.captured += 1
        self.refresh_player_form()   # el primer animal capturado te transforma
        self.set_center(f"Capturaste a {ANIMALS[best.kind]['nombre']}!", 1.6)
        self.cur.refresh()

    # --- Dibuja segun el estado actual ---
    def draw(self):
        self.screen.fill(BG)
        if self.state == MENU:
            self.draw_menu()
        elif self.state == CHOOSE:
            self.draw_choose()
        elif self.state == LOBBY:
            self.draw_play()
            self.draw_lobby()
        elif self.state in (PLAY, WIN, LOSE, PAUSE, SHOP, CRIADERO, HERRERIA):
            self.draw_play()
            if self.state == WIN:
                self.draw_over("VICTORIA", "Venciste al jefe. Vuelve al lobby a criar y mejorar.", GOLD)
            elif self.state == LOSE:
                self.draw_over("DERROTA", "Perdiste contra los animales... Vuelve al lobby e intenta de nuevo.", HP_RED)
            elif self.state == PAUSE:
                self.draw_pause()
            elif self.state == SHOP:
                self.draw_shop()
                self.draw_picker()
            elif self.state == CRIADERO:
                self.draw_criadero()
            elif self.state == HERRERIA:
                self.draw_herreria()
                self.draw_picker()
        if not self.headless:
            pygame.display.flip()

    # --- Pantalla del menu principal ---
    def draw_menu(self):
        s = self.screen
        s.fill((18, 17, 24))
        ui.text(s, self.fonts, TITLE.upper(), "title", WIDTH // 2, HEIGHT // 2 - 90, GOLD, center=True)
        ui.text(s, self.fonts, "Explora la avenida, elige tu personaje, pelea y captura animales.", "mid", WIDTH // 2, HEIGHT // 2 - 20, TEXT, center=True)
        ui.text(s, self.fonts, "WASD / Flechas  mover    CLIC o ESPACIO  atacar    E  capturar    C / rueda  cambiar animal    ESC  pausa", "small", WIDTH // 2, HEIGHT // 2 + 40, TEXT_DIM, center=True)
        blink = 0.5 + 0.5 * math.sin(self.time * 4)
        col = tuple(int(c * (0.5 + blink * 0.5)) for c in WHITE)
        ui.text(s, self.fonts, "Pulsa ENTER para empezar", "big", WIDTH // 2, HEIGHT // 2 + 110, col, center=True)

    # --- Pantalla de eleccion: hombre o mujer (los animales se capturan) ---
    def draw_choose(self):
        s = self.screen
        s.fill((18, 17, 24))
        ui.text(s, self.fonts, "Elige tu personaje", "big", WIDTH // 2, 70, TEXT, center=True)
        ui.text(s, self.fonts, "Hombre o Mujer. Los animales que captures te seguiran.", "small", WIDTH // 2, 108, TEXT_DIM, center=True)
        rects = self.card_rects()
        maxstats = {k: max(ANIMALS[g][k] for g in GANG) for k in ("hp", "speed", "damage")}
        for i, (kind, rect) in enumerate(zip(GANG, rects)):
            a = ANIMALS[kind]
            hover = rect.collidepoint(pygame.mouse.get_pos()) if not self.headless else False
            ui.panel(s, rect, fill=(40, 38, 50) if hover else (32, 30, 40), border=GOLD if hover else (72, 68, 86), radius=12)
            cx = rect.centerx
            img = sprites.get_icon(kind)
            img = pygame.transform.scale_by(img, 2)
            s.blit(img, img.get_rect(center=(cx, rect.y + 78)))
            ui.text(s, self.fonts, a["nombre"], "mid", cx, rect.y + 130, TEXT, center=True)
            ui.text(s, self.fonts, f"[{i+1}]", "small", cx, rect.y + 152, GOLD, center=True)
            if kind in HUMANS:
                ui.text(s, self.fonts, "Corre y pelea (sin dash)", "tiny", cx, rect.y + 170, TEXT_DIM, center=True)
            statx = rect.x + 24
            statw = rect.width - 48
            yy = rect.y + 198
            for key, label, col in (("hp", "VIDA", HP_GREEN), ("speed", "VEL", (110, 190, 240)), ("damage", "ATAQUE", HP_RED)):
                ui.text(s, self.fonts, label, "tiny", statx, yy - 12, TEXT_DIM)
                frac = ANIMALS[kind][key] / maxstats[key]
                bar = pygame.Rect(statx, yy, statw, 9)
                pygame.draw.rect(s, HP_BACK, bar, border_radius=4)
                pygame.draw.rect(s, col, pygame.Rect(statx, yy, int(statw * frac), 9), border_radius=4)
                yy += 30
        ui.text(s, self.fonts, "ESC volver", "tiny", WIDTH // 2, HEIGHT - 30, TEXT_DIM, center=True)

    # --- Dibuja la partida: sala (con sacudida) + HUD ---
    def draw_play(self):
        s = self.screen
        shake = (0, 0)
        if self.shake > 0:
            mag = self.shake * 8
            shake = (random.uniform(-mag, mag), random.uniform(-mag, mag))
        layer = pygame.Surface((WIDTH, HEIGHT))
        self.draw_room(layer)
        self.blit_world_camera(s, layer, shake)
        self.draw_hud()

        # --- Vista previa de la sala vecina al acercarse a una puerta abierta ---
        if self.state == PLAY and self.cur is not None and self.cur.cleared:
            side = self.peek_door()
            nb = self.cur.neighbors.get(side) if side else None
            room = self.rooms.get(nb)
            if room is not None:
                self.draw_peek(s, side, room)

    # --- Vista previa: puerta abierta mas cercana al jugador (o None) ---
    def peek_door(self):
        p = self.player
        best = None
        best_d = DOOR_PEEK_DIST
        for side in self.cur.neighbors:
            dr = pygame.Rect(worldmod.door_rect(side))
            d = math.hypot(p.x - dr.centerx, p.y - dr.centery)
            if d <= best_d:
                best_d = d
                best = side
        return best

    # --- Fondo estatico de una sala (se cachea para no redibujarlo cada frame) ---
    def peek_background(self, room):
        key = (room.gx, room.gy)
        bg = self._peek_bg.get(key)
        if bg is None:
            bg = pygame.Surface((WIDTH, HEIGHT))
            bg.fill(WALL)
            tiles.draw_floor(bg)
            tiles.draw_decor(bg, room)
            tiles.draw_walls(bg)
            self._peek_bg[key] = bg
        return bg

    # --- Panel de vista previa, al lado de la puerta (sin tapar el paso) ---
    def peek_panel_rect(self, side):
        w, h = 232, 180
        if side == "norte":
            return pygame.Rect(WIDTH // 2 + 110, 16, w, h)
        if side == "sur":
            return pygame.Rect(WIDTH // 2 + 110, HEIGHT - 60 - h, w, h)
        if side == "oeste":
            return pygame.Rect(16, HEIGHT // 2 + 110, w, h)
        return pygame.Rect(WIDTH - 16 - w, HEIGHT // 2 + 110, w, h)

    # --- Mini vista de la sala vecina antes de cruzar la puerta ---
    def draw_peek(self, s, side, room):
        surf = self.peek_background(room).copy()
        for o in room.obstacles:
            o.draw(surf)
        vivos = [e for e in room.enemies if e.alive]
        for e in vivos:
            self.draw_fighter(surf, e)

        rect = self.peek_panel_rect(side)
        ui.panel(s, rect, fill=(22, 20, 28), border=GOLD, radius=10)
        ui.text(s, self.fonts, "VISTA PREVIA", "tiny", rect.x + 12, rect.y + 7, GOLD)

        ih = rect.h - 56
        iw = int(ih * WIDTH / HEIGHT)
        img = pygame.transform.smoothscale(surf, (iw, ih))
        img_rect = img.get_rect(center=(rect.centerx, rect.y + 24 + ih // 2))
        s.blit(img, img_rect)
        pygame.draw.rect(s, (72, 68, 86), img_rect, width=2, border_radius=4)

        if any(getattr(e, "boss", False) for e in vivos):
            info, col = "JEFE", HP_RED
        elif vivos:
            info, col = f"{len(vivos)} enemigos", GOLD
        else:
            info, col = "sin enemigos", TEXT_DIM
        ui.text(s, self.fonts, info, "tiny", rect.centerx, rect.bottom - 18, col, center=True)

    # --- Dibuja la sala: piso, adornos, muros, puertas, proyectiles, entidades ---
    def draw_room(self, s):
        pr = PLAY_RECT
        s.fill(WALL, (0, 0, WIDTH, HEIGHT))
        tiles.draw_floor(s)
        tiles.draw_decor(s, self.cur)
        tiles.draw_walls(s)

        for side, nb in self.cur.neighbors.items():
            dr = pygame.Rect(worldmod.door_rect(side))
            opened = self.cur.cleared
            pygame.draw.rect(s, (18, 16, 22), dr.inflate(8, 8), border_radius=8)
            pygame.draw.rect(s, DOOR if opened else DOOR_DARK, dr, border_radius=6)
            pygame.draw.rect(s, (255, 240, 190) if opened else (150, 120, 60), dr, width=3, border_radius=6)
            if not opened:
                for i in range(0, dr.width, 12):
                    pygame.draw.line(s, (90, 70, 40), (dr.left + i, dr.top), (dr.left + i, dr.bottom), 3)

        # Obstaculos destructibles (cajas, cartones, basureros)
        for o in self.cur.obstacles:
            o.draw(s)
            if o.alive and o.hp < o.max_hp:
                art.draw_hp_bar(s, o.x, o.y + o.h // 2 + 8, o.w, 4, o.hp / o.max_hp, GOLD)

        # NPCs
        for n in self.cur.npcs:
            x, y = int(n.x), int(n.y)
            t = n.t * 0.6
            bob = math.sin(t) * 3
            if n.portero:
                self.draw_portal(s, x, y, bob)
            body_col = n.data.get("body", (214, 170, 96))
            accent_col = n.data.get("accent", (150, 108, 52))
            dark_col = tuple(max(0, c - 60) for c in body_col)
            r = n.radius
            cy = int(y + bob)
            # Sombra
            shadow_w = r * 2
            shadow = pygame.Surface((shadow_w, shadow_w // 2), pygame.SRCALPHA)
            pygame.draw.ellipse(shadow, (0, 0, 0, 70), shadow.get_rect())
            s.blit(shadow, shadow.get_rect(center=(x, int(y + r - 2))))
            # Cuerpo (torso con forma de abrigo)
            bw = r + 4
            bh = r + 8
            body_rect = pygame.Rect(x - bw, cy - 2, bw * 2, bh)
            pygame.draw.rect(s, body_col, body_rect, border_radius=8)
            pygame.draw.rect(s, dark_col, body_rect, width=2, border_radius=8)
            # Franja/acento central (ropa)
            pygame.draw.rect(s, accent_col, (x - 2, cy + 2, 4, bh - 6), border_radius=2)
            # Cuello
            pygame.draw.rect(s, (222, 180, 140), (x - 4, cy - 6, 8, 6))
            # Cabeza
            head_r = r - 4
            head_cy = body_rect.top - head_r + 2
            pygame.draw.circle(s, (232, 192, 150), (x, head_cy), head_r)
            pygame.draw.circle(s, dark_col, (x, head_cy), head_r, 2)
            # Pelo
            pygame.draw.arc(s, dark_col, (x - head_r, head_cy - head_r, head_r * 2, head_r * 2),
                            math.radians(20), math.radians(160), max(2, head_r // 2))
            # Ojos
            eye_dx = max(2, head_r // 3)
            pygame.draw.circle(s, (30, 26, 32), (x - eye_dx, head_cy - 1), 1)
            pygame.draw.circle(s, (30, 26, 32), (x + eye_dx, head_cy - 1), 1)
            if n.tienda:
                ui.text(s, self.fonts, "TIENDA [clic]", "tiny", x, head_cy - head_r - 14, GOLD, center=True)
            elif n.criador:
                ui.text(s, self.fonts, "CRIADERO [clic]", "tiny", x, head_cy - head_r - 14, GOLD, center=True)
            elif n.herrero:
                ui.text(s, self.fonts, "Veterinario [clic]", "tiny", x, head_cy - head_r - 14, GOLD, center=True)
            elif n.portero:
                ui.text(s, self.fonts, "MODO AVENTURA [clic]", "tiny", x, head_cy - head_r - 14, GOLD, center=True)
            else:
                ui.text(s, self.fonts, n.nombre, "tiny", x, head_cy - head_r - 14, TEXT_DIM, center=True)

        # Monedas
        for c in self.cur.coins:
            x, y = int(c.x), int(c.y)
            bob = math.sin(c.t) * 1.8
            pygame.draw.circle(s, (238, 200, 96), (x, y + int(bob)), c.radius)
            pygame.draw.circle(s, (255, 230, 150), (x, y + int(bob)), c.radius - 2)

        # Piedras/palos en el piso (solo el humano los puede recoger)
        for it in self.cur.pickups:
            it.draw(s)

        for prj in self.projectiles:
            if getattr(prj, "kind", None) == "piedra":
                pygame.draw.circle(s, (58, 56, 54), (int(prj.x), int(prj.y)), prj.radius)
                pygame.draw.circle(s, (150, 148, 140), (int(prj.x), int(prj.y)), max(1, prj.radius - 2))
                pygame.draw.circle(s, (210, 208, 198), (int(prj.x) - 2, int(prj.y) - 2), 2)
            elif getattr(prj, "kind", None) == "palo":
                ang = getattr(prj, "rot", 0.0)
                dx = math.cos(ang) * 10
                dy = math.sin(ang) * 10
                p1 = (int(prj.x - dx), int(prj.y - dy))
                p2 = (int(prj.x + dx), int(prj.y + dy))
                pygame.draw.line(s, (92, 62, 36), p1, p2, 5)
                pygame.draw.line(s, (160, 118, 72), p1, p2, 2)
            else:
                pygame.draw.circle(s, (240, 240, 220), (int(prj.x), int(prj.y)), prj.radius)
                pygame.draw.circle(s, prj.color, (int(prj.x), int(prj.y)), prj.radius - 2)

        # Se dibujan tambien los que estan muriendo (para ver su animacion)
        for e in self.cur.enemies:
            self.draw_fighter(s, e)
        for a in self.allies:
            self.draw_fighter(s, a)
        if self.waiting_human is not None:
            h = self.waiting_human
            self.draw_fighter(s, h)
            ui.text(s, self.fonts, "ESPERANDO", "tiny", int(h.x), int(h.y) - 40,
                    TEXT_DIM, center=True)
        if self.player.dash_t > 0:
            self.draw_dash(s, self.player)
        self.draw_fighter(s, self.player, is_player=True)

        if self.player.anim > 0:
            self.draw_swing(s, self.player)

    # --- Efecto del dash: estela detras e impacto luminoso alrededor ---
    def draw_dash(self, s, p):
        ang = math.atan2(p.dash_dir[1], p.dash_dir[0])
        r = int(p.radius * 1.5)
        for i in range(1, 4):
            off = i * 13
            cx = int(p.x - math.cos(ang) * off)
            cy = int(p.y - math.sin(ang) * off)
            trail = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
            pygame.draw.circle(trail, (*p.accent, 110 - i * 28), (r, r), max(2, r - i * 3))
            s.blit(trail, trail.get_rect(center=(cx, cy)))
        ring = pygame.Surface((int(p.radius * 4.2), int(p.radius * 4.2)), pygame.SRCALPHA)
        pygame.draw.circle(ring, (255, 255, 255, 90),
                           (ring.get_width() // 2, ring.get_height() // 2),
                           int(p.radius * 1.7), 3)
        s.blit(ring, ring.get_rect(center=(int(p.x), int(p.y))))

    # --- Portal del Portero (lobby): anillo luminoso pulsante ---
    def draw_portal(self, s, x, y, bob=0.0):
        phase = pygame.time.get_ticks() / 1000.0
        r = int(34 + math.sin(phase * 3) * 3)
        c = (r + 12, r + 12)
        ring = pygame.Surface((c[0] * 2, c[1] * 2), pygame.SRCALPHA)
        pygame.draw.circle(ring, (70, 132, 108, 80), c, r + 10)
        pygame.draw.circle(ring, (120, 190, 160, 150), c, r, 4)
        pygame.draw.circle(ring, (170, 230, 200, 190), c, int(r * 0.6), 3)
        for i in range(6):
            a = phase * 2 + i * math.tau / 6
            px = c[0] + math.cos(a) * r * 0.8
            py = c[1] + math.sin(a) * r * 0.8
            pygame.draw.circle(ring, (200, 245, 220, 200), (int(px), int(py)), 3)
        s.blit(ring, ring.get_rect(center=(x, int(y + bob) - 4)))

    # --- Dibuja un luchador: sprite, sombra, marcador y barra de vida ---
    def draw_fighter(self, s, f, is_player=False):
        d = getattr(f, "face_dir", "abajo")
        # --- Estado especial de la animacion: muerte > herido > ataque > caminar ---
        if f.dead:
            state, frame = "muerte", f.death_frame
        elif f.hurt > 0.05:
            state, frame = "dañorecibido", int(f.anim_phase)
        elif f.anim > 0:
            state, frame = "daño", int(f.anim_phase)
        else:
            state, frame = None, (int(f.anim_phase) if f.moving else 0)
        # Parpadeo rojo/blanco al recibir daño (1 = blanco, 2 = rojo)
        dmg = 0
        if f.flash > 0.02 or f.hurt > 0.02:
            dmg = 1 + (pygame.time.get_ticks() // 70) % 2
        img = sprites.get(f.kind, d != "izquierda", frame,
                          dmg, direction=d, state=state)
        if f.boss:
            img = pygame.transform.scale_by(img, 2)
        # Parpadeo durante la invulnerabilidad del dash
        if is_player and getattr(f, "invuln", 0.0) > 0:
            img = img.copy()
            img.set_alpha(170 if (pygame.time.get_ticks() // 55) % 2 else 70)
        feet_y = f.y + f.radius * 0.85
        if f.boss and getattr(f, "jump_t", 0.0) > 0:
            # Arco del salto: el jefe se eleva durante el aviso
            total = max(0.001, getattr(f, "jump_total", 1.0))
            prog = min(1.0, max(0.0, 1.0 - f.jump_t / total))
            feet_y -= math.sin(prog * math.pi) * 46
        rect = img.get_rect()
        rect.midbottom = (int(f.x), int(feet_y))
        shadow_w = f.radius * (2.6 if f.boss else 1.9)
        shadow = pygame.Surface((int(shadow_w), int(shadow_w * 0.5)), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (0, 0, 0, 90), shadow.get_rect())
        s.blit(shadow, shadow.get_rect(center=(int(f.x), int(feet_y - 2))))
        s.blit(img, rect)
        if is_player and getattr(f, "poison_t", 0.0) > 0:
            # Tinte verde del veneno (respeta la silueta del sprite)
            tint = img.copy()
            tint.fill((140, 255, 140, 255), special_flags=pygame.BLEND_RGBA_MULT)
            tint.set_alpha(150)
            s.blit(tint, rect)
            now = pygame.time.get_ticks() / 400.0
            for i in range(3):
                bt = (now + i * 0.33) % 1.0
                bx = int(f.x - 9 + i * 9)
                by = int(feet_y - 6 - bt * 34)
                pygame.draw.circle(s, (150, 235, 150), (bx, by), max(1, int(3 * (1 - bt))))
        if f.boss:
            pygame.draw.circle(s, GOLD, (int(f.x), int(feet_y - f.radius * 1.4)), int(f.radius * 1.6), 3)
            if getattr(f, "damage_reduction", 0.0) > 0:
                ui.text(s, self.fonts, f"BLINDAJE -{int(f.damage_reduction * 100)}% daño", "tiny",
                        int(f.x), int(feet_y + 16), (150, 210, 255), center=True)
            # Telegraph del salto: marca donde caera y se cierra con el tiempo
            if getattr(f, "jump_t", 0.0) > 0:
                total = max(0.001, getattr(f, "jump_total", 1.0))
                prog = min(1.0, max(0.0, 1.0 - f.jump_t / total))
                jx = int(getattr(f, "jump_x", f.x))
                jy = int(getattr(f, "jump_y", f.y))
                rr = int(BOSS_JUMP_RADIUS)
                surf = pygame.Surface((rr * 2 + 24, rr * 2 + 24), pygame.SRCALPHA)
                c = (rr + 12, rr + 12)
                pygame.draw.circle(surf, (255, 120, 60, 60), c, rr)
                pygame.draw.circle(surf, (255, 150, 90, 200), c, rr, 3)
                pygame.draw.circle(surf, (255, 215, 160, 230), c, max(2, int(rr * (1.0 - prog))), 3)
                pygame.draw.line(surf, (255, 200, 160, 200), (c[0] - 12, c[1]), (c[0] + 12, c[1]), 2)
                pygame.draw.line(surf, (255, 200, 160, 200), (c[0], c[1] - 12), (c[0], c[1] + 12), 2)
                s.blit(surf, surf.get_rect(center=(jx, jy)))
            # Impacto del salto: onda expansiva tras aterrizar
            if getattr(f, "jump_impact", 0.0) > 0:
                k = max(0.0, min(1.0, f.jump_impact / 0.35))
                rr = int(BOSS_JUMP_RADIUS * (1.5 - k))
                shock = pygame.Surface((rr * 2 + 20, rr * 2 + 20), pygame.SRCALPHA)
                c = (rr + 10, rr + 10)
                pygame.draw.circle(shock, (255, 180, 120, int(190 * k)), c, rr, 5)
                pygame.draw.circle(shock, (255, 255, 240, int(130 * k)), c, max(2, int(rr * 0.6)), 3)
                s.blit(shock, shock.get_rect(center=(int(f.x), int(f.y))))
            # Telegraph de la habilidad: el jefe se detiene y carga (anillo que
            # se cierra + brillo creciente) antes de lanzar el proyectil.
            if getattr(f, "charge_t", 0.0) > 0:
                total = max(0.001, getattr(f, "charge_total", 1.0))
                prog = min(1.0, max(0.0, 1.0 - f.charge_t / total))
                cx, cy = int(f.x), int(f.y - f.radius * 0.4)
                outer = int(f.radius * 3.4)
                ring = pygame.Surface((outer * 2, outer * 2), pygame.SRCALPHA)
                pygame.draw.circle(ring, (*BOSS_SHOT_COLOR, 150), (outer, outer), outer, 4)
                pulse = int(f.radius * (1.6 + 0.9 * math.sin(pygame.time.get_ticks() / 60)))
                pygame.draw.circle(ring, (*BOSS_SHOT_COLOR, 190), (outer, outer), pulse, 3)
                pygame.draw.circle(ring, (255, 210, 150, int(120 * prog)),
                                   (outer, outer), int(f.radius * 3.4 * prog))
                s.blit(ring, ring.get_rect(center=(cx, cy)))
        # --- Aviso de la pausa de reaccion al entrar a la sala (enemigos quietos) ---
        if getattr(f, "grace", 0.0) > 0 and not f.dead:
            blink = int(pygame.time.get_ticks() / 140) % 2
            col = (255, 235, 130) if blink else (255, 175, 60)
            ui.text(s, self.fonts, "!", "small",
                    int(f.x), int(feet_y - f.radius * 3.0), col, center=True)
        show_bar = (not is_player) and (not f.dead) and f.hp < f.max_hp
        if show_bar:
            color = HP_ALLY if f.team == "ally" else HP_RED
            art.draw_hp_bar(s, f.x, feet_y - f.radius * 2.6, f.radius * 2.4, 5, f.hp / f.max_hp, color)

    # --- Efecto del golpe: arco (melee) o circulo (a distancia) ---
    def draw_swing(self, s, f):
        r = int(f.reach)
        rect = pygame.Rect(int(f.x - r), int(f.y - r), r * 2, r * 2)
        if f.ranged:
            pygame.draw.circle(s, (255, 255, 255, 120), (int(f.x), int(f.y)), 8, 2)
            return
        start = f.facing - 0.6
        end = f.facing + 0.6
        pygame.draw.arc(s, WHITE, rect, -end, -start, 4)

    # --- HUD: panel del jugador, minimapa y mensajes en pantalla ---
    def draw_hud(self):
        s = self.screen
        f = self.player
        panel = pygame.Rect(16, 16, 344, 112)
        ui.panel(s, panel, fill=(20, 19, 26), border=(70, 66, 84), radius=10)
        icon = sprites.get_icon(f.kind)
        s.blit(icon, icon.get_rect(center=(panel.x + 34, panel.y + 37)))
        ui.text(s, self.fonts, f.nombre, "small", panel.x + 64, panel.y + 6, TEXT)
        bar = pygame.Rect(panel.x + 64, panel.y + 28, 210, 12)
        pygame.draw.rect(s, HP_BACK, bar, border_radius=5)
        pygame.draw.rect(s, HP_RED, pygame.Rect(bar.x, bar.y, int(bar.width * f.hp / f.max_hp), bar.height), border_radius=5)
        ui.text(s, self.fonts, f"{int(f.hp)}/{int(f.max_hp)}", "tiny", bar.x + 6, bar.y - 2, WHITE)
        ui.text(s, self.fonts, f"Equipo {len(self.allies)}/{TEAM_MAX}   Capturados {self.captured}   Oro {self.gold}", "tiny", panel.x + 64, panel.y + 46, TEXT_DIM)

        # Animal activo (se cambia con C o la rueda del raton)
        if self.allies:
            active = self.active_animal()
            if active is not None:
                alive = [a for a in self.allies if a.alive]
                pos = alive.index(active) + 1 if active in alive else 0
                label = f"Activo: {active.nombre} ({pos}/{len(alive)})"
                if self.state == LOBBY:
                    label += f"   HP {int(active.hp)}/{int(active.max_hp)}"
                else:
                    label += "   [C / rueda]"
                ui.text(s, self.fonts, label, "tiny", panel.x + 64, panel.y + 86, TEXT_DIM)

        # Barra del dash (solo si el animal tiene la habilidad)
        if getattr(f, "dash_enabled", False):
            dbar = pygame.Rect(panel.x + 64, panel.y + 68, 210, 14)
            ready = f.dash_cd <= 0
            frac = 1.0 if ready else max(0.0, 1.0 - f.dash_cd / DASH_COOLDOWN)
            pygame.draw.rect(s, HP_BACK, dbar, border_radius=5)
            if frac > 0:
                pygame.draw.rect(s, GOLD if ready else (120, 110, 70),
                                 pygame.Rect(dbar.x, dbar.y, int(dbar.width * frac), dbar.height),
                                 border_radius=5)
            label = "DASH [SHIFT]" if ready else f"DASH {f.dash_cd:.1f}s"
            ui.text(s, self.fonts, label, "tiny", dbar.centerx, dbar.centery,
                    WHITE, center=True)
        elif getattr(f, "is_human", False):
            # El humano no tiene dash: compensa lanzando piedras/palos
            stones = getattr(self.player, "stones", 0)
            sticks = getattr(self.player, "sticks", 0)
            ui.text(s, self.fonts,
                    f"Piedras {stones}/{THROW_MAX_STONES}  Palos {sticks}/{THROW_MAX_STICKS}  [F / clic der]",
                    "tiny", panel.x + 64, panel.y + 68, TEXT_DIM)

        # Indicador de veneno (trampas de basurero)
        if getattr(f, "poison_t", 0.0) > 0:
            ui.text(s, self.fonts, f"ENVENENADO  {f.poison_t:.1f}s", "small",
                    WIDTH // 2, 30, (150, 235, 150), center=True)

        if self.state != LOBBY and self.rooms:
            ui.draw_minimap(s, self.fonts, self.rooms, (self.cur.gx, self.cur.gy))

        if self.msg_t > 0:
            ui.text(s, self.fonts, self.msg, "small", WIDTH // 2, HEIGHT - 46, TEXT, center=True)
        if not self.cur.cleared and not self.cur.start:
            ui.text(s, self.fonts, "SALA BLOQUEADA - elimina a todos", "tiny", WIDTH // 2, HEIGHT - 22, HP_RED, center=True)

        if self.center_msg_t > 0:
            ui.text(s, self.fonts, self.center_msg, "big", WIDTH // 2, HEIGHT // 2 - 120, GOLD, center=True)

    # --- Menu de pausa: muestra la SEMILLA del mundo actual ---
    def draw_pause(self):
        s = self.screen
        ui.dim_screen(s, 175)
        panel = pygame.Rect(0, 0, 540, 366)
        panel.center = (WIDTH // 2, HEIGHT // 2)
        ui.panel(s, panel, fill=(24, 23, 32), border=(96, 90, 116), radius=14)
        cx = WIDTH // 2
        y = panel.y
        ui.text(s, self.fonts, "PAUSA", "title", cx, y + 40, GOLD, center=True)
        ui.text(s, self.fonts, "Semilla del mundo", "small", cx, y + 96, TEXT_DIM, center=True)
        ui.text(s, self.fonts, str(self.current_seed), "title", cx, y + 140, WHITE, center=True)
       
        ui.text(s, self.fonts, "ESC / ENTER    Continuar", "small", cx, y + 226, TEXT, center=True)
        ui.text(s, self.fonts, "R    Reiniciar este mundo  (misma semilla)", "small", cx, y + 254, TEXT, center=True)
        ui.text(s, self.fonts, "N    Mundo nuevo  (semilla nueva)", "small", cx, y + 282, TEXT, center=True)
        ui.text(s, self.fonts, "L    Volver al lobby  (hub)", "small", cx, y + 310, TEXT, center=True)
        ui.text(s, self.fonts, "M    Volver al menu", "small", cx, y + 338, TEXT_DIM, center=True)

    # --- Tienda (SHOP) ---
    def draw_shop(self):
        s = self.screen
        ui.dim_screen(s, 175)
        panel = pygame.Rect(0, 0, 560, 420)
        panel.center = (WIDTH // 2, HEIGHT // 2)
        ui.panel(s, panel, fill=(24, 23, 32), border=(96, 90, 116), radius=14)
        cx = WIDTH // 2
        y = panel.y
        ui.text(s, self.fonts, "TIENDA", "title", cx, y + 40, GOLD, center=True)
        if self.shop_npc:
            ui.text(s, self.fonts, f"{self.shop_npc.nombre}: elegí a quién fortalecer al comprar",
                    "small", cx, y + 84, TEXT_DIM, center=True)
        else:
            ui.text(s, self.fonts, "Elegí a quién curar/mejorar al comprar",
                    "small", cx, y + 84, TEXT, center=True)
        for i, item in enumerate(SHOP_ITEMS):
            r = self.shop_rects()[i]
            hover = r.collidepoint(pygame.mouse.get_pos()) if not self.headless else False
            ui.panel(s, r, fill=(36, 34, 46) if hover else (30, 28, 38), border=GOLD if hover else (80, 76, 94), radius=10)
            ui.text(s, self.fonts, f"[{i+1}] {item['label']}", "small", r.x + 16, r.y + 16, TEXT)
            ui.text(s, self.fonts, item["desc"], "tiny", r.x + 16, r.y + 38, TEXT_DIM)
            ui.text(s, self.fonts, f"{item['precio']} Oro", "small", r.right - 16, r.y + 20, GOLD, center_y=True, center=False, align_right=True)
        ui.text(s, self.fonts, f"Oro: {self.gold}", "small", cx, panel.bottom - 56, GOLD, center=True)
        ui.text(s, self.fonts, "CLIC para comprar  |  ESC para volver", "tiny", cx, panel.bottom - 20, TEXT_DIM, center=True)

    # --- Texto de ayuda del LOBBY (hub) ---
    def draw_lobby(self):
        s = self.screen
        cx = WIDTH // 2
        ui.text(s, self.fonts, "LOBBY", "mid", cx, HEIGHT - 132, GOLD, center=True)
        ui.text(s, self.fonts,
                "PORTERO: modo aventura  ·  CRIADERO: criar  ·  VETERINARIO: Mejora tus animales  ·  MERCADER: comprar",
                "small", cx, HEIGHT - 104, TEXT, center=True)
        ui.text(s, self.fonts,
                "WASD / Flechas mover   ·   CLIC sobre un NPC para hablar   ·   C / rueda cambiar animal   ·   ESC salir al menú",
                "tiny", cx, HEIGHT - 80, TEXT_DIM, center=True)

    # --- Pantalla del Criadero (elegir 2 padres y criar una cria mejorada) ---
    def draw_criadero(self):
        s = self.screen
        ui.dim_screen(s, 185)
        p = self.criadero_panel()
        ui.panel(s, p, fill=(24, 23, 32), border=(96, 90, 116), radius=14)
        cx = WIDTH // 2
        ui.text(s, self.fonts, "CRIADERO", "title", cx, p.y + 40, GOLD, center=True)
        ui.text(s, self.fonts,
                "Elige DOS padres: la cría hereda lo mejor de cada uno y sube sus estadísticas.",
                "small", cx, p.y + 84, TEXT, center=True)
        ui.text(s, self.fonts,
                f"Oro: {self.gold}   ·   Equipo {len(self.allies)}/{TEAM_MAX}   ·   Clic-derecho libera a un animal",
                "tiny", cx, p.y + 108, TEXT_DIM, center=True)

        if not self.allies:
            ui.text(s, self.fonts, "No tienes animales. Captura algunos en el modo aventura.",
                    "mid", cx, p.y + 260, TEXT_DIM, center=True)
        rects = self.criadero_row_rects()
        for i, (a, r) in enumerate(zip(self.allies, rects)):
            sel = a in self.breed_sel
            hover = r.collidepoint(pygame.mouse.get_pos()) if not self.headless else False
            fill = (58, 48, 74) if sel else ((38, 36, 48) if hover else (30, 28, 38))
            ui.panel(s, r, fill=fill, border=GOLD if sel else (80, 76, 94), radius=9)
            key = "0" if i == 9 else str(i + 1)
            ui.text(s, self.fonts, f"[{key}]", "tiny", r.x + 8, r.y + 6, GOLD)
            ui.text(s, self.fonts, f"{a.nombre}  Gen {getattr(a, 'gen', 1)}", "small", r.x + 42, r.y + 5, TEXT)
            ui.text(s, self.fonts, f"HP {int(a.max_hp)}   DMG {int(a.damage)}   VEL {int(a.speed)}",
                    "tiny", r.x + 42, r.y + 25, TEXT_DIM)
            if sel:
                ui.text(s, self.fonts, "PADRE", "tiny", r.right - 12, r.centery, GOLD,
                        center_y=True, align_right=True)

        # --- Resumen de la crianza + coste ---
        fy = p.bottom - 150
        if len(self.breed_sel) == 2:
            a, b = self.breed_sel
            prev = breed_preview(a, b)
            ui.text(s, self.fonts, f"Padres: {a.nombre} + {b.nombre}", "small", cx, fy, TEXT, center=True)
            ui.text(s, self.fonts,
                    f"Cría estimada ({ANIMALS[prev['kind']]['nombre']}, Gen {prev['gen']}):  "
                    f"HP {int(prev['hp'])}   DMG {int(prev['damage'])}   VEL {int(prev['speed'])}",
                    "small", cx, fy + 26, HP_GREEN, center=True)
            ui.text(s, self.fonts, f"Coste: {self.breed_cost(a, b)} oro", "small", cx, fy + 52, GOLD, center=True)
        else:
            ui.text(s, self.fonts, f"Elegí {2 - len(self.breed_sel)} padre(s) más...",
                    "small", cx, fy + 26, TEXT_DIM, center=True)

        # --- Boton CRIAR ---
        br = self.criadero_breed_rect()
        can = False
        if len(self.breed_sel) == 2:
            can = (len(self.allies) < TEAM_MAX and
                   self.gold >= self.breed_cost(self.breed_sel[0], self.breed_sel[1]))
        hover = br.collidepoint(pygame.mouse.get_pos()) if not self.headless else False
        ui.panel(s, br, fill=(70, 58, 96) if can else (40, 38, 48),
                 border=GOLD if (can and hover) else ((120, 110, 150) if can else (70, 66, 84)), radius=10)
        ui.text(s, self.fonts, "CRIAR  [ENTER]", "mid", br.centerx, br.centery,
                WHITE if can else TEXT_DIM, center=True)
        ui.text(s, self.fonts, "ESC volver", "tiny", cx, p.bottom - 8, TEXT_DIM, center=True)

    # --- Pantalla de la Herreria (mejoras permanentes del jugador) ---
    def draw_herreria(self):
        s = self.screen
        ui.dim_screen(s, 185)
        panel = pygame.Rect(0, 0, 620, 500)
        panel.center = (WIDTH // 2, HEIGHT // 2)
        ui.panel(s, panel, fill=(24, 23, 32), border=(96, 90, 116), radius=14)
        cx = WIDTH // 2
        y = panel.y
        ui.text(s, self.fonts, "Veterinario", "title", cx, y + 40, GOLD, center=True)
        ui.text(s, self.fonts,
                "Mejoras permanentes: elige a quién mejorar al comprar",
                "small", cx, y + 86, TEXT, center=True)
        for i, item in enumerate(HERRERO_ITEMS):
            r = self.herrero_rects()[i]
            hover = r.collidepoint(pygame.mouse.get_pos()) if not self.headless else False
            price = item["base"]
            can = self.gold >= price
            ui.panel(s, r, fill=(36, 34, 46) if hover else (30, 28, 38),
                     border=GOLD if (can and hover) else (80, 76, 94), radius=10)
            ui.text(s, self.fonts, f"[{i+1}] {item['label']}", "small", r.x + 16, r.y + 10, TEXT)
            ui.text(s, self.fonts, f"{item['desc']}", "tiny", r.x + 16, r.y + 34, TEXT_DIM)
            ui.text(s, self.fonts, f"Desde {price} Oro", "small", r.right - 16, r.centery,
                    GOLD if can else HP_RED, center_y=True, align_right=True)
        ui.text(s, self.fonts, f"Oro: {self.gold}", "small", cx, panel.bottom - 54, GOLD, center=True)
        ui.text(s, self.fonts, "1-4 o CLIC para mejorar  |  ESC para volver", "tiny", cx,
                panel.bottom - 22, TEXT_DIM, center=True)

    # --- Selector de objetivo (humano o un animal concreto) ---
    def draw_picker(self):
        pk = self.picker
        if pk is None:
            return
        s = self.screen
        ui.dim_screen(s, 140)
        panel, rects = self.picker_rects()
        ui.panel(s, panel, fill=(24, 23, 32), border=GOLD, radius=14)
        mode = pk["mode"]
        item = SHOP_ITEMS[pk["item"]] if mode == "shop" else HERRERO_ITEMS[pk["item"]]
        title = "¿A quién curar?" if item["key"] == "cura" else "¿A quién mejorar?"
        ui.text(s, self.fonts, title, "title", panel.centerx, panel.y + 34, GOLD, center=True)
        ui.text(s, self.fonts, f"{item['label']}: {item['desc']}", "small",
                panel.centerx, panel.y + 72, TEXT, center=True)
        p = self.player
        for i, ((ally, kind), r) in enumerate(zip(pk["targets"], rects)):
            hover = r.collidepoint(pygame.mouse.get_pos()) if not self.headless else False
            ui.panel(s, r, fill=(48, 44, 62) if hover else (30, 28, 38),
                     border=GOLD if hover else (80, 76, 94), radius=9)
            if ally is None:
                st = p.form(kind)
                if p.is_human:
                    hp, mhp = p.hp, p.max_hp
                    dmg, spd = p.damage, p.speed
                else:
                    hp = st["hp"]
                    mhp = float(ANIMALS[kind]["hp"]) + st["bonus_hp"]
                    dmg = ANIMALS[kind]["damage"] + st["bonus_damage"]
                    spd = ANIMALS[kind]["speed"] + st["bonus_speed"]
                name = f"{ANIMALS[kind]['nombre']} (humano)"
            else:
                hp, mhp = ally.hp, ally.max_hp
                dmg, spd = ally.damage, ally.speed
                name = ally.nombre
                if getattr(ally, "gen", 1) > 1:
                    name += f"  Gen {ally.gen}"
            ui.text(s, self.fonts, f"[{i+1}] {name}", "small", r.x + 12, r.y + 5, TEXT)
            ui.text(s, self.fonts,
                    f"HP {int(hp)}/{int(mhp)}   DMG {int(dmg)}   VEL {int(spd)}",
                    "tiny", r.x + 12, r.y + 25, TEXT_DIM)
            if mode == "herreria":
                price = self.herrero_price(pk["item"], ally)
                lvl = self.target_levels(ally).get(item["key"], 0)
                txt = f"Nv {lvl}  {price} Oro"
            else:
                price = item["precio"]
                txt = f"{price} Oro"
            ui.text(s, self.fonts, txt, "small", r.right - 12, r.centery,
                    GOLD if self.gold >= price else HP_RED,
                    center_y=True, align_right=True)
        ui.text(s, self.fonts, "1-9 o CLIC para elegir  |  ESC cancelar", "tiny",
                panel.centerx, panel.bottom - 18, TEXT_DIM, center=True)

    # --- Pantalla final de victoria / derrota ---
    def draw_over(self, title, sub, color):
        s = self.screen
        ui.dim_screen(s, 190)
        ui.text(s, self.fonts, title, "title", WIDTH // 2, HEIGHT // 2 - 50, color, center=True)
        ui.text(s, self.fonts, sub, "mid", WIDTH // 2, HEIGHT // 2 + 20, TEXT, center=True)
        ui.text(s, self.fonts, f"Animales capturados: {self.captured}", "small", WIDTH // 2, HEIGHT // 2 + 60, TEXT_DIM, center=True)
        ui.text(s, self.fonts, "Pulsa R para volver al lobby", "small", WIDTH // 2, HEIGHT // 2 + 100, WHITE, center=True)
