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
    ANIMALS, GANG, TEAM_MAX, CAPTURE_RANGE, CAPTURE_HP_FRAC,
    SHOP_ITEMS, SHOP_RANGE, COIN_MIN, COIN_MAX, BOSS_COINS,
    DASH_COOLDOWN, DASH_DAMAGE, DASH_KNOCK, DASH_REACH,
    BOSS_SHOT_COLOR,
)
import art
import world as worldmod
import ui
import sprites
import tiles
from entities import Player, Enemy, Ally, Projectile, Coin, Obstacle, clamp

# --- Estados posibles del juego ---
MENU, CHOOSE, PLAY, WIN, LOSE, PAUSE, SHOP = "menu", "choose", "play", "win", "lose", "pause", "shop"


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
        self.projectiles = []
        self.choose_index = 1
        self.captured = 0
        self.center_msg = ""
        self.center_msg_t = 0.0
        self.shake = 0.0
        self.transition_lock = 0.0
        self.time = 0.0
        self.msg = ""
        self.msg_t = 0.0

    # --- Arranca una partida nueva con el animal elegido ("kind") ---
    #     Como Minecraft: cada mundo nuevo usa una semilla distinta al azar.
    #     Si se pasa "seed" (o se fijo en el constructor, para tests) se respeta.
    def start_run(self, kind, seed=None):
        if seed is None:
            seed = self.seed if self.seed is not None else random.randrange(1, 2 ** 31)
        self.current_seed = seed
        self.rooms, self.start = worldmod.generate(num_rooms=7, seed=seed)
        self.cur = self.rooms[self.start]
        self.cur.spawn()
        cx, cy = WIDTH / 2, HEIGHT / 2
        self.player = Player(kind, cx, cy - 60)
        self.allies = []
        self.projectiles = []
        self.captured = 0
        self.gold = 0
        self.shop_npc = None
        self.state = PLAY
        self.flash_msg("Encuentra el jefe y limpia la avenida")

    # --- Reinicia la partida con la MISMA semilla (mismo mundo) ---
    def restart_world(self):
        self.start_run(self.player.kind, seed=self.current_seed)

    # --- Genera un mundo NUEVO con otra semilla (cambia el mapa) ---
    def new_world(self):
        self.seed = None
        self.start_run(self.player.kind)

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
                if e.key in (pygame.K_1, pygame.K_KP1):
                    self.start_run(GANG[0])
                elif e.key in (pygame.K_2, pygame.K_KP2):
                    self.start_run(GANG[1])
                elif e.key in (pygame.K_3, pygame.K_KP3):
                    self.start_run(GANG[2])
                elif e.key == pygame.K_ESCAPE:
                    self.state = MENU
            elif self.state in (WIN, LOSE):
                if e.key == pygame.K_r:
                    self.reset()
                elif e.key == pygame.K_ESCAPE:
                    self.reset()
            elif self.state == PLAY:
                if e.key == pygame.K_e:
                    self.try_capture()
                elif e.key in (pygame.K_LSHIFT, pygame.K_RSHIFT, pygame.K_q):
                    self.try_dash()
                elif e.key == pygame.K_ESCAPE:
                    self.state = PAUSE
            elif self.state == PAUSE:
                if e.key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_p):
                    self.state = PLAY
                elif e.key == pygame.K_r:
                    self.restart_world()
                elif e.key == pygame.K_n:
                    self.new_world()
                elif e.key == pygame.K_m:
                    self.reset()
            elif self.state == SHOP:
                if e.key == pygame.K_ESCAPE:
                    self.state = PLAY
                elif e.key in (pygame.K_1, pygame.K_KP1):
                    self.buy(0)
                elif e.key in (pygame.K_2, pygame.K_KP2):
                    self.buy(1)
                elif e.key in (pygame.K_3, pygame.K_KP3):
                    self.buy(2)
                elif e.key in (pygame.K_4, pygame.K_KP4):
                    self.buy(3)

        if e.type == pygame.MOUSEBUTTONDOWN:
            if e.button == 1:
                if self.state == CHOOSE:
                    idx = self.card_at(e.pos)
                    if idx is not None:
                        self.start_run(GANG[idx])
                elif self.state == PLAY:
                    self.click_npc(e.pos)
                elif self.state == SHOP:
                    idx = self.shop_item_at(e.pos)
                    if idx is not None:
                        self.buy(idx)

    # --- Clic en un NPC: abre tienda (mercader) o muestra su frase ---
    def click_npc(self, pos):
        p = self.player
        for n in self.cur.npcs:
            hit = pygame.Rect(0, 0, n.radius * 2 + 24, n.radius * 3 + 54)
            hit.center = (int(n.x), int(n.y) - 12)
            if hit.collidepoint(pos):
                if math.hypot(n.x - p.x, n.y - p.y) > SHOP_RANGE:
                    self.flash_msg("Acercate para hablar")
                    return
                if n.tienda:
                    self.shop_npc = n
                    self.state = SHOP
                else:
                    self.set_center(n.data.get("texto", "..."), 2.4)
                return

    # --- Compra un item de la tienda (por indice) ---
    def buy(self, idx):
        if idx < 0 or idx >= len(SHOP_ITEMS):
            return
        item = SHOP_ITEMS[idx]
        if self.gold < item["precio"]:
            self.flash_msg("No te alcanza el oro")
            return
        p = self.player
        key = item["key"]
        if key == "cura":
            if p.hp >= p.max_hp:
                self.flash_msg("Ya tenes la vida al maximo")
                return
            p.hp = p.max_hp
        elif key == "vida":
            p.max_hp += 25
            p.hp += 25
        elif key == "danio":
            p.damage += 2
        elif key == "vel":
            p.speed += 18
        self.gold -= item["precio"]
        self.set_center(f"Compraste {item['label']}!", 1.2)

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

    # --- Rectangulos de las 3 cartas de seleccion ---
    def card_rects(self):
        cw, ch = 250, 300
        gap = 30
        total = cw * 3 + gap * 2
        x0 = (WIDTH - total) // 2
        y0 = (HEIGHT - ch) // 2 + 20
        return [pygame.Rect(x0 + i * (cw + gap), y0, cw, ch) for i in range(3)]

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
            self.start_run(GANG[1])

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
        return pygame.mouse.get_pos()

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

    # --- Update de la partida: jugador, enemigos, aliados y proyectiles ---
    def update_play(self, dt):
        p = self.player
        dx, dy = self.movement()
        p.handle_input(dt, dx, dy, self.aim_pos())
        p.tick_timers(dt)

        if self.headless and p.can_dash() and random.random() < 0.01:
            self.try_dash()
        if p.dash_t > 0:
            self.dash_hit()

        if self.attack_pressed() and p.can_attack():
            self.player_attack()

        for e in self.cur.enemies:
            if e.alive:
                e.update(dt, p, self.projectiles)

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

        self.separate_all()

        for pr in self.projectiles:
            pr.update(dt)
        self.resolve_projectiles()
        self.projectiles = [pr for pr in self.projectiles if not pr.dead]

        self.cur.refresh()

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
                self.flash_msg(f"¡{o.nombre} rota! +{count} oro")
        # Se queda un momento hecho astillas y luego desaparece
        self.cur.obstacles = [o for o in self.cur.obstacles
                              if o.alive or (o.death_ticks and now - o.death_ticks < 500)]
        self.allies = [a for a in self.allies
                       if a.alive or (a.death_ticks and now - a.death_ticks < 900)]

        if not self.cur.cleared and not self.cur.start:
            pass
        self.check_transition()

        if self.cur.boss and self.cur.spawned and self.cur.cleared:
            self.state = WIN
            return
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
        if self.state != PLAY or p is None or not p.can_dash():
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
                t.take_damage(DASH_DAMAGE)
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
                    pr.dead = True
                    if pr.team == "enemy":
                        self.shake = min(0.5, self.shake + 0.2)
                    break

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
        self.set_center(f"Capturaste a {ANIMALS[best.kind]['nombre']}!", 1.6)
        self.cur.refresh()

    # --- Dibuja segun el estado actual ---
    def draw(self):
        self.screen.fill(BG)
        if self.state == MENU:
            self.draw_menu()
        elif self.state == CHOOSE:
            self.draw_choose()
        elif self.state in (PLAY, WIN, LOSE, PAUSE, SHOP):
            self.draw_play()
            if self.state == WIN:
                self.draw_over("VICTORIA", "Toda la avenida es tuya ahora que venciste al jefe.", GOLD)
            elif self.state == LOSE:
                self.draw_over("DERROTA", "Tu animal cayo en combate.", HP_RED)
            elif self.state == PAUSE:
                self.draw_pause()
            elif self.state == SHOP:
                self.draw_shop()
        if not self.headless:
            pygame.display.flip()

    # --- Pantalla del menu principal ---
    def draw_menu(self):
        s = self.screen
        s.fill((18, 17, 24))
        ui.text(s, self.fonts, TITLE.upper(), "title", WIDTH // 2, HEIGHT // 2 - 90, GOLD, center=True)
        ui.text(s, self.fonts, "Explora la avenida, elige tu perro, pelea y captura animales.", "mid", WIDTH // 2, HEIGHT // 2 - 20, TEXT, center=True)
        ui.text(s, self.fonts, "WASD / Flechas  mover    CLIC o ESPACIO  atacar    E  capturar    ESC  pausa", "small", WIDTH // 2, HEIGHT // 2 + 40, TEXT_DIM, center=True)
        blink = 0.5 + 0.5 * math.sin(self.time * 4)
        col = tuple(int(c * (0.5 + blink * 0.5)) for c in WHITE)
        ui.text(s, self.fonts, "Pulsa ENTER para empezar", "big", WIDTH // 2, HEIGHT // 2 + 110, col, center=True)

    # --- Pantalla de eleccion: 3 cartas con los perros y sus estadisticas ---
    def draw_choose(self):
        s = self.screen
        s.fill((18, 17, 24))
        ui.text(s, self.fonts, "Te encuentras una manada de perros", "big", WIDTH // 2, 70, TEXT, center=True)
        ui.text(s, self.fonts, "Elige al que sera tu companero de aventura", "small", WIDTH // 2, 108, TEXT_DIM, center=True)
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
            ui.text(s, self.fonts, f"[{i+1}]", "small", cx, rect.y + 156, GOLD, center=True)
            statx = rect.x + 24
            statw = rect.width - 48
            yy = rect.y + 190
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
        s.blit(layer, shake)
        self.draw_hud()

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
            else:
                ui.text(s, self.fonts, n.nombre, "tiny", x, head_cy - head_r - 14, TEXT_DIM, center=True)

        # Monedas
        for c in self.cur.coins:
            x, y = int(c.x), int(c.y)
            bob = math.sin(c.t) * 1.8
            pygame.draw.circle(s, (238, 200, 96), (x, y + int(bob)), c.radius)
            pygame.draw.circle(s, (255, 230, 150), (x, y + int(bob)), c.radius - 2)

        for prj in self.projectiles:
            pygame.draw.circle(s, (240, 240, 220), (int(prj.x), int(prj.y)), prj.radius)
            pygame.draw.circle(s, prj.color, (int(prj.x), int(prj.y)), prj.radius - 2)

        # Se dibujan tambien los que estan muriendo (para ver su animacion)
        for e in self.cur.enemies:
            self.draw_fighter(s, e)
        for a in self.allies:
            self.draw_fighter(s, a)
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
        rect = img.get_rect()
        feet_y = f.y + f.radius * 0.85
        rect.midbottom = (int(f.x), int(feet_y))
        shadow_w = f.radius * (2.6 if f.boss else 1.9)
        shadow = pygame.Surface((int(shadow_w), int(shadow_w * 0.5)), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (0, 0, 0, 90), shadow.get_rect())
        s.blit(shadow, shadow.get_rect(center=(int(f.x), int(feet_y - 2))))
        s.blit(img, rect)
        if f.boss:
            pygame.draw.circle(s, GOLD, (int(f.x), int(feet_y - f.radius * 1.4)), int(f.radius * 1.6), 3)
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
        panel = pygame.Rect(16, 16, 300, 96)
        ui.panel(s, panel, fill=(20, 19, 26), border=(70, 66, 84), radius=10)
        icon = sprites.get_icon(f.kind)
        s.blit(icon, icon.get_rect(center=(panel.x + 34, panel.y + 37)))
        ui.text(s, self.fonts, f.nombre, "small", panel.x + 64, panel.y + 6, TEXT)
        bar = pygame.Rect(panel.x + 64, panel.y + 28, 210, 12)
        pygame.draw.rect(s, HP_BACK, bar, border_radius=5)
        pygame.draw.rect(s, HP_RED, pygame.Rect(bar.x, bar.y, int(bar.width * f.hp / f.max_hp), bar.height), border_radius=5)
        ui.text(s, self.fonts, f"{int(f.hp)}/{int(f.max_hp)}", "tiny", bar.x + 6, bar.y - 2, WHITE)
        ui.text(s, self.fonts, f"Equipo {len(self.allies)}/{TEAM_MAX}   Capturados {self.captured}   Oro {self.gold}", "tiny", panel.x + 64, panel.y + 46, TEXT_DIM)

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
        panel = pygame.Rect(0, 0, 540, 336)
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
        ui.text(s, self.fonts, "M    Volver al menu", "small", cx, y + 310, TEXT_DIM, center=True)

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
            ui.text(s, self.fonts, f"{self.shop_npc.nombre}:", "small", cx, y + 84, TEXT_DIM, center=True)
        ui.text(s, self.fonts, "Compra para fortalecer a tu animal", "small", cx, y + 112, TEXT, center=True)
        for i, item in enumerate(SHOP_ITEMS):
            r = self.shop_rects()[i]
            hover = r.collidepoint(pygame.mouse.get_pos()) if not self.headless else False
            ui.panel(s, r, fill=(36, 34, 46) if hover else (30, 28, 38), border=GOLD if hover else (80, 76, 94), radius=10)
            ui.text(s, self.fonts, f"[{i+1}] {item['label']}", "small", r.x + 16, r.y + 16, TEXT)
            ui.text(s, self.fonts, item["desc"], "tiny", r.x + 16, r.y + 38, TEXT_DIM)
            ui.text(s, self.fonts, f"{item['precio']} Oro", "small", r.right - 16, r.y + 20, GOLD, center_y=True, center=False, align_right=True)
        ui.text(s, self.fonts, f"Oro: {self.gold}", "small", cx, y + 390 - 60, GOLD, center=True)
        ui.text(s, self.fonts, "1-4 o CLIC para comprar  |  ESC para volver", "tiny", cx, y + 390 - 20, TEXT_DIM, center=True)

    # --- Pantalla final de victoria / derrota ---
    def draw_over(self, title, sub, color):
        s = self.screen
        ui.dim_screen(s, 190)
        ui.text(s, self.fonts, title, "title", WIDTH // 2, HEIGHT // 2 - 50, color, center=True)
        ui.text(s, self.fonts, sub, "mid", WIDTH // 2, HEIGHT // 2 + 20, TEXT, center=True)
        ui.text(s, self.fonts, f"Animales capturados: {self.captured}", "small", WIDTH // 2, HEIGHT // 2 + 60, TEXT_DIM, center=True)
        ui.text(s, self.fonts, "Pulsa R para volver al menu", "small", WIDTH // 2, HEIGHT // 2 + 100, WHITE, center=True)
