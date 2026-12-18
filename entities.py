# ============================================================================
# entities.py - PERSONAJES Y PROYECTILES
# ----------------------------------------------------------------------------
# Define las clases que "viven" en el juego:
#   Fighter    -> base comun (vida, movimiento, ataque, animacion)
#   Player     -> el que controlas
#   Enemy      -> enemigos (incluye al jefe)
#   Ally       -> companeros capturados que pelean solos
#   Projectile -> disparos (paloma, pez, ave, etc.)
# ============================================================================

import math
import random
import pygame
from settings import (
    ANIMALS, HUMANS, PLAY_RECT, NPCS, COIN_RADIUS, COIN_MAGNET, OBSTACLES, TRAP_CHANCE,
    DASH_COOLDOWN, DASH_TIME, DASH_SPEED, DASH_INVULN, DASH_DAMAGE,
    THROW_MAX_STONES, THROW_MAX_STICKS, PICKUP_RADIUS,
    BOSS_CHARGE_MIN, BOSS_CHARGE_MAX, BOSS_ABILITY_CD, BOSS_ABILITY_RANGE,
    BOSS_ABILITY_MIN, BOSS_SHOT_DAMAGE, BOSS_SHOT_SPEED, BOSS_SHOT_SIZE,
    BOSS_SHOT_COLOR,
    BOSS_JUMP_CD, BOSS_JUMP_WINDUP, BOSS_JUMP_RANGE, BOSS_JUMP_RADIUS,
    BOSS_JUMP_DAMAGE, BOSS_ALLY_DAMAGE_MULT,
    BREED_HP_GAIN, BREED_DMG_GAIN, BREED_SPD_GAIN, BREED_VAR,
    BREED_MUTATION_CHANCE, BREED_MUTATION_MULT,
)


# --- Helpers ---
def clamp(v, lo, hi):
    # Limita v al rango [lo, hi]
    return max(lo, min(hi, v))


def dist2(a, b):
    # Distancia al cuadrado (mas rapido que la real; sirve para comparar)
    dx = a.x - b.x
    dy = a.y - b.y
    return dx * dx + dy * dy


def dir_from_vec(dx, dy):
    # Devuelve la direccion cardinal ("arriba","abajo","izquierda","derecha")
    # segun el mayor componente del vector de movimiento. En pantalla la Y
    # crece hacia abajo, por eso dy>0 es "abajo".
    if abs(dx) >= abs(dy):
        return "derecha" if dx >= 0 else "izquierda"
    return "abajo" if dy >= 0 else "arriba"


# ============================================================================
# Fighter: base de todos los "luchadores".
# Copia las estadisticas del animal (ANIMALS[kind]) y guarda estado de juego.
# ============================================================================
class Fighter:
    def __init__(self, kind, x, y, team="enemy"):
        s = ANIMALS[kind]
        # --- Estadisticas (tomadas del catalogo/escenario) ---
        self.kind = kind
        self.nombre = s["nombre"]
        self.shape = s["shape"]
        self.body = s["body"]
        self.accent = s["accent"]
        self.max_hp = float(s["hp"])
        self.hp = self.max_hp
        self.speed = s["speed"]
        self.damage = s["damage"]
        self.radius = s["radius"]
        self.reach = s["reach"]
        self.cooldown = s["cooldown"]
        self.ranged = s["ranged"]
        self.proj_speed = s["proj_speed"]
        # --- Posicion y movimiento ---
        self.x = float(x)
        self.y = float(y)
        self.vx = 0.0
        self.vy = 0.0
        self.facing = 0.0            # angulo hacia donde mira (apuntado)
        self.face_dir = "abajo"      # direccion cardinal para la animacion
        # --- Estado de combate/animacion ---
        self.attack_timer = 0.0      # enfriamiento de ataque restante
        self.anim = 0.0              # temporizador de animacion de golpe
        self.hurt = 0.0              # tinte rojo al recibir dano
        self.flash = 0.0             # destello blanco
        self.team = team             # "player" / "enemy" / "ally"
        self.dead = False
        self.boss = False
        self.damage_reduction = 0.0  # fraccion de dano que ignora (0..1; lo usa el jefe)
        self.moving = False          # se esta moviendo este cuadro?
        self.anim_phase = 0.0        # acumulador para el frame de animacion
        self.death_ticks = None      # ms en que murio (para la animacion de muerte)
        self.coin_dropped = False    # ya solto sus monedas al morir?

    @property
    def alive(self):
        return not self.dead and self.hp > 0

    @property
    def death_frame(self):
        # Frame de la animacion de muerte, segun el tiempo real transcurrido.
        if self.death_ticks is None:
            return 0
        return (pygame.time.get_ticks() - self.death_ticks) // 120

    def take_damage(self, amount, ignore_invuln=False):
        # Recibe dano; si llega a 0, muere. Invulnerable (dash) no recibe dano,
        # salvo que ignore_invuln=True (lo usa el veneno de las trampas).
        if self.dead:
            return
        if not ignore_invuln and getattr(self, "invuln", 0.0) > 0:
            return
        dr = getattr(self, "damage_reduction", 0.0)
        if dr > 0:
            amount *= (1.0 - dr)      # el jefe reduce el dano segun tus aliados
        self.hp -= amount
        self.hurt = 1.0
        self.flash = 1.0
        self.anim_phase = 0.0        # reinicia la animacion (daño recibido)
        if self.hp <= 0:
            self.hp = 0
            self.dead = True
            self.death_ticks = pygame.time.get_ticks()

    def can_attack(self):
        return self.attack_timer <= 0

    def start_attack(self):
        # Reinicia el enfriamiento y dispara la animacion de golpe
        self.attack_timer = self.cooldown
        self.anim = 0.16
        self.anim_phase = 0.0        # reinicia la animacion (golpe desde el frame 0)

    def move_dir(self, dx, dy, dt):
        # Mueve en la direccion (dx,dy) normalizada a velocidad*speed
        mag = math.hypot(dx, dy)
        if mag == 0:
            self.vx = 0.0
            self.vy = 0.0
            self.moving = False
            return
        self.moving = True
        dx /= mag
        dy /= mag
        self.x += dx * self.speed * dt
        self.y += dy * self.speed * dt
        self.facing = math.atan2(dy, dx)
        self.face_dir = dir_from_vec(dx, dy)   # direccion para la animacion

    def clamp_room(self):
        # No deja salir de la habitacion
        pr = PLAY_RECT
        self.x = clamp(self.x, pr.left + self.radius, pr.right - self.radius)
        self.y = clamp(self.y, pr.top + self.radius, pr.bottom - self.radius)

    def tick_timers(self, dt):
        # Avanza todos los temporizadores: caminata, enfriamiento, animaciones
        self.anim_phase += dt * 9.0   # reloj de animacion (caminar / atacar / etc.)
        if self.attack_timer > 0:
            self.attack_timer -= dt
        if self.anim > 0:
            self.anim -= dt
        if self.hurt > 0:
            self.hurt = max(0.0, self.hurt - dt * 3.0)
        if self.flash > 0:
            self.flash = max(0.0, self.flash - dt * 6.0)


# ============================================================================
# Player: el jugador. Se mueve con las teclas y apunta con el mouse.
# ============================================================================
class Player(Fighter):
    def __init__(self, kind, x, y):
        super().__init__(kind, x, y, team="player")
        # --- Forma humana (vida/mejoras propias) y animal que controlamos ---
        #     El humano guarda su vida y mejoras en form_state. Cuando el jugador
        #     controla un animal usa la vida y las estadisticas de ESE aliado,
        #     asi cada animal conserva su propia vida y sus propias mejoras.
        self.human_kind = kind
        self.form_state = {}
        self.form(kind)
        self.animal_form = None      # Ally que controlamos (None = humano)
        self.is_human = kind in HUMANS
        self.dash_enabled = not self.is_human   # el humano solo corre
        self.dash_cd = 0.0          # enfriamiento de dash restante
        self.dash_t = 0.0           # tiempo de dash restante
        self.invuln = 0.0           # invulnerabilidad restante
        self.dash_dir = (1.0, 0.0)  # direccion de la embestida
        self.dash_seq = 0           # numero de dash (para no repetir golpes)
        self.dash_damage = DASH_DAMAGE   # dano del dash (el Herrero lo mejora)
        self.poison_t = 0.0          # tiempo de veneno restante (s)
        self.poison_acc = 0.0        # acumulador hasta el proximo tick de veneno
        # --- Piedras y palos: SOLO el humano los recoge y los lanza ---
        self.stones = 0              # piedras cargadas
        self.sticks = 0              # palos cargados
        self.throw_cd = 0.0          # enfriamiento entre lanzamientos (s)

    # --- Estado de la forma HUMANA: vida actual + mejoras propias ---
    def form(self, kind):
        st = self.form_state.get(kind)
        if st is None:
            st = {"hp": float(ANIMALS[kind]["hp"]),
                  "bonus_hp": 0.0, "bonus_damage": 0.0,
                  "bonus_speed": 0.0, "bonus_dash": 0.0}
            self.form_state[kind] = st
        return st

    # --- Aplica las constantes (sprite, tamano, ataque) de una especie ---
    def _apply_kind(self, kind):
        s = ANIMALS[kind]
        self.kind = kind
        self.nombre = s["nombre"]
        self.shape = s["shape"]
        self.body = s["body"]
        self.accent = s["accent"]
        self.radius = s["radius"]
        self.reach = s["reach"]
        self.cooldown = s["cooldown"]
        self.ranged = s["ranged"]
        self.proj_speed = s["proj_speed"]
        self.is_human = kind in HUMANS
        self.dash_enabled = not self.is_human

    def _after_form_change(self):
        self.dead = self.hp <= 0
        self.death_ticks = None
        self.hurt = 0.0
        self.flash = 0.0
        self.attack_timer = 0.0
        self.dash_t = 0.0
        self.dash_cd = 0.0
        self.invuln = max(self.invuln, 0.9)   # respiro al cambiar de forma

    # --- Vuelve al humano elegido (conserva su vida y sus mejoras) ---
    def set_human_form(self):
        if self.animal_form is not None:
            self.animal_form.hp = self.hp
            self.animal_form = None
        st = self.form(self.human_kind)
        self._apply_kind(self.human_kind)
        s = ANIMALS[self.human_kind]
        self.max_hp = float(s["hp"]) + st["bonus_hp"]
        self.damage = s["damage"] + st["bonus_damage"]
        self.speed = s["speed"] + st["bonus_speed"]
        self.dash_damage = DASH_DAMAGE + st["bonus_dash"]
        self.hp = max(0.0, min(self.max_hp, st["hp"]))
        self._after_form_change()

    # --- Toma el cuerpo de un aliado: usa SU vida y SUS estadisticas ---
    def set_animal_form(self, ally):
        if self.animal_form is not None and self.animal_form is not ally:
            self.animal_form.hp = self.hp
        self._apply_kind(ally.kind)
        self.animal_form = ally
        self.max_hp = float(ally.max_hp)
        self.damage = ally.damage
        self.speed = ally.speed
        self.dash_damage = DASH_DAMAGE + getattr(ally, "bonus_dash", 0.0)
        self.hp = max(0.0, min(self.max_hp, ally.hp))
        self._after_form_change()

    # --- Refresca stats/vida del animal controlado (mejoras, dano del cuerpo) ---
    def sync_animal_form(self, ally):
        if self.animal_form is not ally:
            self.set_animal_form(ally)
            return
        self.max_hp = float(ally.max_hp)
        self.damage = ally.damage
        self.speed = ally.speed
        self.dash_damage = DASH_DAMAGE + getattr(ally, "bonus_dash", 0.0)
        self.hp = max(0.0, min(self.max_hp, ally.hp))

    # --- Mantiene sincronizada la vida de la forma actual al recibir dano ---
    def take_damage(self, amount, ignore_invuln=False):
        super().take_damage(amount, ignore_invuln)
        if self.animal_form is not None:
            self.animal_form.hp = self.hp
            if self.dead:
                self.animal_form.dead = True
                if self.animal_form.death_ticks is None:
                    self.animal_form.death_ticks = (self.death_ticks
                                                    or pygame.time.get_ticks())
        else:
            self.form(self.kind)["hp"] = self.hp

    # --- Mejoras permanentes del HUMANO (tienda y herreria) ---
    def add_max_hp(self, amt, kind=None):
        kind = kind or self.human_kind
        st = self.form(kind)
        st["bonus_hp"] += amt
        st["hp"] = min(float(ANIMALS[kind]["hp"]) + st["bonus_hp"], st["hp"] + amt)
        if kind == self.kind:
            self.max_hp += amt
            self.hp += amt
            st["hp"] = self.hp

    def add_damage(self, amt, kind=None):
        kind = kind or self.human_kind
        self.form(kind)["bonus_damage"] += amt
        if kind == self.kind:
            self.damage += amt

    def add_speed(self, amt, kind=None):
        kind = kind or self.human_kind
        self.form(kind)["bonus_speed"] += amt
        if kind == self.kind:
            self.speed += amt

    def add_dash_damage(self, amt, kind=None):
        kind = kind or self.human_kind
        self.form(kind)["bonus_dash"] += amt
        if kind == self.kind:
            self.dash_damage += amt

    def can_dash(self):
        return self.dash_enabled and not self.dead \
            and self.dash_cd <= 0 and self.dash_t <= 0

    # --- Recoge una piedra o un palo (False si no puede: no es humano / lleno) ---
    def add_throwable(self, kind):
        if self.animal_form is not None or self.is_human is False:
            return False
        if kind == "piedra":
            if self.stones >= THROW_MAX_STONES:
                return False
            self.stones += 1
            return True
        if kind == "palo":
            if self.sticks >= THROW_MAX_STICKS:
                return False
            self.sticks += 1
            return True
        return False

    # --- El humano consume el proyectil que va a lanzar (None si no tiene) ---
    def take_throwable(self):
        if self.animal_form is not None:
            return None
        if self.stones > 0:
            self.stones -= 1
            return "piedra"
        if self.sticks > 0:
            self.sticks -= 1
            return "palo"
        return None

    def start_dash(self, dx=0.0, dy=0.0):
        # Lanza la embestida hacia (dx,dy) o, sin direccion, hacia donde apunta
        mag = math.hypot(dx, dy)
        if mag > 0.01:
            self.dash_dir = (dx / mag, dy / mag)
        else:
            self.dash_dir = (math.cos(self.facing), math.sin(self.facing))
        self.dash_t = DASH_TIME
        self.dash_cd = DASH_COOLDOWN
        self.invuln = DASH_TIME + DASH_INVULN   # inmune durante (y un poco mas)
        self.dash_seq += 1
        self.moving = True
        self.anim_phase = 0.0

    def tick_timers(self, dt):
        super().tick_timers(dt)
        if self.dash_cd > 0:
            self.dash_cd = max(0.0, self.dash_cd - dt)
        if self.invuln > 0:
            self.invuln = max(0.0, self.invuln - dt)
        if self.dash_t > 0:
            self.dash_t = max(0.0, self.dash_t - dt)
        if self.throw_cd > 0:
            self.throw_cd = max(0.0, self.throw_cd - dt)

    def full_heal(self):
        # Cura y REVIVE solo la forma actual (al entrar al lobby o empezar una
        # incursion el jugador es el humano). Los animales NO se curan: conservan
        # la vida con la que pelearon.
        # Tambien limpia el veneno; sin esto el jugador quedaba "dead" tras morir
        # y no podia dashear ni recibir dano de veneno.
        self.hp = self.max_hp
        if self.animal_form is not None:
            self.animal_form.hp = self.animal_form.max_hp
            self.animal_form.dead = False
            self.animal_form.death_ticks = None
        else:
            self.form(self.kind)["hp"] = self.hp
        self.dead = False
        self.death_ticks = None
        self.invuln = 0.0
        self.hurt = 0.0
        self.flash = 0.0
        self.dash_t = 0.0
        self.dash_cd = 0.0
        self.poison_t = 0.0
        self.poison_acc = 0.0

    def handle_input(self, dt, dx, dy, aim_pos):
        # dx,dy = direccion de las teclas; aim_pos = posicion del mouse
        if self.dash_t > 0:
            # Durante la embestida se ignora el teclado: avanza a DASH_SPEED
            self.x += self.dash_dir[0] * DASH_SPEED * dt
            self.y += self.dash_dir[1] * DASH_SPEED * dt
            self.facing = math.atan2(self.dash_dir[1], self.dash_dir[0])
            self.face_dir = dir_from_vec(self.dash_dir[0], self.dash_dir[1])
            self.moving = True
            self.clamp_room()
            return
        self.move_dir(dx, dy, dt)
        if aim_pos is not None:
            ax = aim_pos[0] - self.x
            ay = aim_pos[1] - self.y
            if abs(ax) + abs(ay) > 4:
                self.facing = math.atan2(ay, ax)   # mira hacia el mouse
        self.clamp_room()


# ============================================================================
# Enemy: enemigo controlado por IA.
#   Persigue al jugador, ataca de cerca o a distancia, tiene "empuje" (knock).
# ============================================================================
class Enemy(Fighter):
    def __init__(self, kind, x, y, depth=0, boss=False):
        super().__init__(kind, x, y, team="enemy")
        # --- Si es jefe: mas vida, dano, tamanio; un poco mas lento ---
        if boss:
            self.boss = True
            self.max_hp *= 3.2
            self.hp = self.max_hp
            self.damage *= 1.5
            self.radius += 8
            self.speed *= 0.85
        # --- Escalado por profundidad de la sala (mas dificil mas adentro) ---
        elif depth > 0:
            self.max_hp *= 1.0 + depth * 0.12
            self.hp = self.max_hp
            self.damage *= 1.0 + depth * 0.08
        # --- Estado de IA ---
        self.wander = random.uniform(0, math.tau)    # direccion de deambuleo
        self.wander_t = random.uniform(0.4, 1.4)     # tiempo hasta cambiar de rumbo
        self.knock_x = 0.0                            # empuje recibido
        self.knock_y = 0.0
        self.grace = 0.0                              # pausa de reaccion al entrar a la sala
        # --- Habilidad especial (solo el jefe) ---
        self.charge_t = 0.0        # tiempo de carga restante (0 = no esta cargando)
        self.charge_total = 0.0    # duracion total de la carga actual
        self.ability_cd = 0.0      # enfriamiento de la habilidad
        # --- Salto anti-aliados (solo el jefe) ---
        self.jump_t = 0.0          # aviso restante antes de caer (0 = no esta saltando)
        self.jump_total = 0.0      # duracion total del aviso
        self.jump_cd = 0.0         # enfriamiento entre saltos
        self.jump_x = 0.0          # punto de aterrizaje (x)
        self.jump_y = 0.0          # punto de aterrizaje (y)
        self.jump_sx = 0.0         # punto de origen del salto (x)
        self.jump_sy = 0.0         # punto de origen del salto (y)
        self.jump_impact = 0.0     # efecto de onda expansiva tras aterrizar

    def update(self, dt, player, projectiles, allies=None):
        allies = allies or []
        self.tick_timers(dt)
        if self.jump_impact > 0:
            self.jump_impact = max(0.0, self.jump_impact - dt)
        self.moving = False
        # --- Pausa de reaccion: al entrar a la sala el enemigo se queda quieto
        #     (sin perseguir ni atacar) para darle tiempo al jugador ---
        if self.grace > 0.0:
            self.grace = max(0.0, self.grace - dt)
            self.clamp_room()
            return
        # Si no esta atacando ni siendo empujado, mira hacia "adelante"
        if self.anim <= 0 and self.knock_x == 0 and self.knock_y == 0:
            self.facing = 0
        dx = player.x - self.x
        dy = player.y - self.y
        d = math.hypot(dx, dy) or 1.0

        # --- Aplicar empuje (knockback) con friccion ---
        if self.knock_x != 0 or self.knock_y != 0:
            self.x += self.knock_x * dt
            self.y += self.knock_y * dt
            self.knock_x *= 0.86
            self.knock_y *= 0.86
            if abs(self.knock_x) < 8:
                self.knock_x = 0.0
            if abs(self.knock_y) < 8:
                self.knock_y = 0.0

        # --- Habilidades del jefe ---
        if self.boss:
            self.ability_cd = max(0.0, self.ability_cd - dt)
            self.jump_cd = max(0.0, self.jump_cd - dt)
            # --- Salto anti-aliados: se eleva y cae sobre un aliado ---
            if self.jump_t > 0:
                self.jump_t -= dt
                # Viaja hacia el punto de caida a lo largo del aviso (salto)
                t = 1.0 - max(0.0, self.jump_t) / max(0.001, self.jump_total)
                self.x = self.jump_sx + (self.jump_x - self.jump_sx) * t
                self.y = self.jump_sy + (self.jump_y - self.jump_sy) * t
                self.facing = math.atan2(self.jump_y - self.jump_sy, self.jump_x - self.jump_sx)
                if self.jump_t <= 0:
                    self._jump_land(player, allies)
                    self.jump_cd = BOSS_JUMP_CD
                self.clamp_room()
                return
            # Con aliados vivos a tiro, prioriza el salto para eliminarlos
            if self.jump_cd <= 0:
                tgt = self._pick_ally(allies)
                if tgt is not None and \
                        (tgt.x - self.x) ** 2 + (tgt.y - self.y) ** 2 <= BOSS_JUMP_RANGE ** 2:
                    self.jump_sx, self.jump_sy = self.x, self.y
                    self.jump_x, self.jump_y = tgt.x, tgt.y
                    self.jump_t = BOSS_JUMP_WINDUP
                    self.jump_total = self.jump_t
                    self.facing = math.atan2(self.jump_y - self.y, self.jump_x - self.x)
                    self.clamp_room()
                    return
            # Proyectil cargado (se detiene, carga y dispara)
            if self.charge_t > 0:                    # cargando: se queda quieto
                self.charge_t -= dt
                self.facing = math.atan2(dy, dx)     # sigue apuntando al jugador
                if self.charge_t <= 0:
                    self._boss_blast(player, projectiles)
                    self.ability_cd = BOSS_ABILITY_CD
                self._separate(player)
                self.clamp_room()
                return
            if self.ability_cd <= 0 and BOSS_ABILITY_MIN <= d <= BOSS_ABILITY_RANGE:
                self.charge_t = random.uniform(BOSS_CHARGE_MIN, BOSS_CHARGE_MAX)
                self.charge_total = self.charge_t
                self.facing = math.atan2(dy, dx)
                self._separate(player)
                self.clamp_room()
                return

        # --- Comportamiento si ataca a distancia ---
        if self.ranged:
            if d < self.reach:
                self.facing = math.atan2(dy, dx)
                if d > self.reach * 0.5:      # mantiene distancia
                    self.move_dir(dx, dy, dt * 0.5)
                if self.can_attack():
                    self.start_attack()
                    spread = random.uniform(-0.08, 0.08)   # leve dispersion
                    self._shoot(player, spread, projectiles)
            else:
                # Deambula cuando el jugador esta lejos
                self.wander_t -= dt
                if self.wander_t <= 0:
                    self.wander = random.uniform(0, math.tau)
                    self.wander_t = random.uniform(0.5, 1.6)
                self.move_dir(math.cos(self.wander), math.sin(self.wander), dt * 0.6)
        # --- Comportamiento cuerpo a cuerpo ---
        else:
            self.facing = math.atan2(dy, dx)
            if d > self.radius + player.radius + 2:   # se acerca
                self.move_dir(dx, dy, dt)
            elif self.can_attack():                    # golpea
                self.start_attack()
                player.take_damage(self.damage)

        self._separate(player)   # evita superponerse con el jugador
        self.clamp_room()

    def _shoot(self, player, spread, projectiles):
        # Dispara un proyectil hacia el jugador (con dispersion)
        ang = math.atan2(player.y - self.y, player.x - self.x) + spread
        projectiles.append(
            Projectile(self.x, self.y, ang, self.proj_speed, self.damage, "enemy", self.accent)
        )

    def _boss_blast(self, player, projectiles):
        # Lanza el proyectil cargado hacia el jugador (grande y visible)
        ang = math.atan2(player.y - self.y, player.x - self.x)
        pr = Projectile(self.x, self.y, ang, BOSS_SHOT_SPEED,
                        BOSS_SHOT_DAMAGE, "enemy", BOSS_SHOT_COLOR)
        pr.radius = BOSS_SHOT_SIZE
        projectiles.append(pr)

    def _pick_ally(self, allies):
        # Aliado vivo mas debil: el jefe intenta eliminarlo de un salto
        best = None
        best_hp = 1e18
        for a in allies:
            if a.alive and a.hp < best_hp:
                best_hp = a.hp
                best = a
        return best

    def _jump_land(self, player, allies):
        # Aterriza en el punto marcado y golpea en area: mucho mas dano a los
        # aliados (puede matarlos), dano normal al jugador si lo alcanza.
        self.x, self.y = self.jump_x, self.jump_y
        self.clamp_room()
        self.jump_impact = 0.35
        r = BOSS_JUMP_RADIUS
        for a in allies:
            if a.alive and (a.x - self.x) ** 2 + (a.y - self.y) ** 2 <= (r + a.radius) ** 2:
                a.take_damage(BOSS_JUMP_DAMAGE * BOSS_ALLY_DAMAGE_MULT)
        if (player.x - self.x) ** 2 + (player.y - self.y) ** 2 <= (r + player.radius) ** 2:
            player.take_damage(BOSS_JUMP_DAMAGE)

    def _separate(self, other):
        # Empuja suavemente si esta demasiado cerca de "other"
        dx = self.x - other.x
        dy = self.y - other.y
        d = math.hypot(dx, dy)
        min_d = self.radius + other.radius
        if 0 < d < min_d:
            push = (min_d - d) / d * 0.5
            self.x += dx * push
            self.y += dy * push


# ============================================================================
# Ally: animal capturado que pelea de tu lado, controlado por IA.
# ============================================================================
class Ally(Fighter):
    def __init__(self, kind, x, y, gen=1):
        super().__init__(kind, x, y, team="ally")
        self.retarget = 0.0    # tiempo hasta buscar otro objetivo
        self.target = None     # enemigo actual
        self.gen = gen         # generacion (1 = salvaje, sube al criar)
        self.herreria = {}     # mejoras compradas para ESTE animal (nivel por key)
        self.bonus_dash = 0.0  # dano extra de dash cuando lo controla el jugador

    # --- Mejoras permanentes aplicadas a este animal en particular ---
    def add_max_hp(self, amt):
        self.max_hp += amt
        self.hp = min(self.max_hp, self.hp + amt)

    def add_damage(self, amt):
        self.damage += amt

    def add_speed(self, amt):
        self.speed += amt

    def add_dash_damage(self, amt):
        self.bonus_dash += amt

    def update(self, dt, player, enemies, projectiles):
        self.tick_timers(dt)
        self.moving = False
        # --- Elegir objetivo cada 0.4s (el mas cercano) ---
        self.retarget -= dt
        if self.retarget <= 0 or self.target is None or not self.target.alive:
            self.retarget = 0.4
            self.target = self._nearest(player, enemies)

        tgt = self.target
        if tgt is not None:
            dx = tgt.x - self.x
            dy = tgt.y - self.y
            d = math.hypot(dx, dy) or 1.0
            self.facing = math.atan2(dy, dx)
            stop = self.radius + tgt.radius + max(0, self.reach - self.radius * 2) * 0.5
            # --- Si ataca a distancia ---
            if self.ranged:
                if d > self.reach:
                    self.move_dir(dx, dy, dt)
                elif d < self.reach * 0.6:
                    self.move_dir(-dx, -dy, dt * 0.6)   # se aleja si esta muy cerca
                if self.can_attack():
                    self.start_attack()
                    ang = math.atan2(dy, dx) + random.uniform(-0.06, 0.06)
                    projectiles.append(
                        Projectile(self.x, self.y, ang, self.proj_speed, self.damage, "ally", self.accent)
                    )
            # --- Si ataca cuerpo a cuerpo ---
            else:
                if d > stop:
                    self.move_dir(dx, dy, dt)
                elif self.can_attack():
                    self.start_attack()
                    tgt.take_damage(self.damage)
                    tgt.knock_x = math.cos(self.facing) * 90   # empuja al enemigo
                    tgt.knock_y = math.sin(self.facing) * 90
        else:
            # Sin enemigos: sigue al jugador si esta lejos
            dx = player.x - self.x
            dy = player.y - self.y
            d = math.hypot(dx, dy)
            if d > 90:
                self.move_dir(dx, dy, dt)
                self.facing = math.atan2(dy, dx)

        self.clamp_room()

    def _nearest(self, player, enemies):
        # Devuelve el enemigo vivo mas cercano
        best = None
        best_d = 1e9
        for e in enemies:
            if not e.alive:
                continue
            d = (e.x - self.x) ** 2 + (e.y - self.y) ** 2
            if d < best_d:
                best_d = d
                best = e
        return best


# ============================================================================
# CRIANZA: combina dos aliados ("padres") y devuelve una cria mejorada.
#   - Hereda la ESPECIE (kind) del padre mas fuerte.
#   - Cada estadistica parte del mejor valor de los dos padres y sube un %
#     con algo de azar; hay una probabilidad de mutacion (mejora extra).
#   - La generacion de la cria es la mayor de los padres + 1.
#   Los padres NO se consumen (los conserva el jugador).
# ============================================================================
def _parent_strength(a):
    return a.max_hp + a.damage * 8 + a.speed * 0.6


def breed_kind(a, b):
    # Especie de la cria: la del padre con mayor "fuerza" total
    return a.kind if _parent_strength(a) >= _parent_strength(b) else b.kind


def breed_stats(a, b):
    # Valores base (sin azar) que hereda la cria de los padres
    return (
        max(a.max_hp, b.max_hp) * BREED_HP_GAIN,
        max(a.damage, b.damage) * BREED_DMG_GAIN,
        max(a.speed, b.speed) * BREED_SPD_GAIN,
    )


def breed_preview(a, b):
    # Estimacion determinista de la cria (para la interfaz del Criadero)
    hp, dmg, spd = breed_stats(a, b)
    return dict(kind=breed_kind(a, b), hp=hp, damage=dmg, speed=spd,
                gen=max(getattr(a, "gen", 1), getattr(b, "gen", 1)) + 1)


def breed_allies(a, b):
    # Cria real: aplica azar y posible mutacion sobre la herencia de los padres
    kind = breed_kind(a, b)
    hp, dmg, spd = breed_stats(a, b)

    def roll():
        return 1.0 + random.uniform(-BREED_VAR, BREED_VAR)

    child = Ally(kind, (a.x + b.x) * 0.5, (a.y + b.y) * 0.5)
    child.gen = max(getattr(a, "gen", 1), getattr(b, "gen", 1)) + 1
    child.max_hp = hp * roll()
    child.hp = child.max_hp
    child.damage = dmg * roll()
    child.speed = spd * roll()
    # Mutacion: una estadistica al azar recibe un empujon extra
    if random.random() < BREED_MUTATION_CHANCE:
        stat = random.choice(("max_hp", "damage", "speed"))
        setattr(child, stat, getattr(child, stat) * BREED_MUTATION_MULT)
        if stat == "max_hp":
            child.hp = child.max_hp
        child.mutated = True
    else:
        child.mutated = False
    return child


# ============================================================================
# Projectile: disparo que viaja en linea recta y hace dano al chocar.
# ============================================================================
class Projectile:
    def __init__(self, x, y, ang, speed, damage, team, color,
                 kind=None, radius=6, life=1.6, knock=0.0):
        self.x = float(x)
        self.y = float(y)
        self.vx = math.cos(ang) * speed
        self.vy = math.sin(ang) * speed
        self.damage = damage
        self.team = team          # de quien es (no golpea a su propio equipo)
        self.color = color
        self.radius = radius
        self.life = life          # segundos de vida
        self.dead = False
        self.kind = kind          # "piedra" / "palo" / None
        self.knock = knock        # empuje al impactar
        self.rot = ang            # rotacion visual (palo girando)
        self.spin = 0.0           # velocidad de giro visual (rad/s)

    def update(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.life -= dt
        self.rot += self.spin * dt
        # Muere al agotar su vida o al salir de la habitacion
        pr = PLAY_RECT
        if self.life <= 0 or self.x < pr.left or self.x > pr.right or self.y < pr.top or self.y > pr.bottom:
            self.dead = True


# ============================================================================
# Pickup: piedra o palo tirado en el piso. SOLO el humano puede recogerlo
# (caminando por encima) y luego lanzarlo con clic derecho o la tecla F.
# ============================================================================
class Pickup:
    def __init__(self, kind, x, y):
        self.kind = kind          # "piedra" / "palo"
        self.nombre = "Piedra" if kind == "piedra" else "Palo"
        self.x = float(x)
        self.y = float(y)
        self.radius = PICKUP_RADIUS
        self.t = random.uniform(0, math.tau)
        self.dead = False

    def update(self, dt):
        self.t += dt * 3.0

    def draw(self, s):
        x, y = int(self.x), int(self.y + math.sin(self.t) * 1.6)
        # Sombra
        sh = pygame.Surface((self.radius * 2 + 8, max(6, self.radius + 4)), pygame.SRCALPHA)
        pygame.draw.ellipse(sh, (0, 0, 0, 80), sh.get_rect())
        s.blit(sh, sh.get_rect(center=(x, int(self.y) + self.radius - 2)))
        if self.kind == "piedra":
            pygame.draw.circle(s, (54, 52, 50), (x, y), self.radius)
            pygame.draw.circle(s, (128, 126, 120), (x, y), self.radius - 2)
            pygame.draw.circle(s, (176, 174, 166), (x - 2, y - 2), max(1, self.radius // 3))
        else:
            pygame.draw.line(s, (74, 50, 30), (x - 10, y + 5), (x + 10, y - 5), 5)
            pygame.draw.line(s, (138, 98, 58), (x - 10, y + 4), (x + 10, y - 6), 3)
            pygame.draw.circle(s, (160, 118, 72), (x + 10, y - 6), 2)
        # Destello dorado para que se vea sobre el asfalto
        gl = pygame.Surface((10, 10), pygame.SRCALPHA)
        pygame.draw.circle(gl, (238, 200, 96, 210), (5, 5), 2)
        s.blit(gl, (x - 5, y - self.radius - 9))


# ============================================================================
# Coin: moneda que sueltan los enemigos al morir. Se recoge al pasar cerca.
# ============================================================================
class Coin:
    def __init__(self, x, y, value=1):
        self.x = float(x)
        self.y = float(y)
        self.value = value
        self.radius = COIN_RADIUS
        self.t = random.uniform(0, math.tau)   # fase del vaiven
        self.dead = False

    def update(self, dt, player):
        self.t += dt * 4.0
        dx = player.x - self.x
        dy = player.y - self.y
        d = math.hypot(dx, dy)
        # Iman: de cerca la moneda se va acercando sola al jugador
        if 0 < d < COIN_MAGNET:
            pull = (1 - d / COIN_MAGNET) * 420 * dt
            self.x += dx / d * pull
            self.y += dy / d * pull
        if d < player.radius + self.radius:
            self.dead = True


# ============================================================================
# Obstacle: caja, carton o basurero destructible.
#   Tiene colision (los cuerpos no lo atraviesan), recibe dano melee o de
#   proyectiles y al destruirse suelta monedas aleatorias (en game.py).
# ============================================================================
class Obstacle:
    def __init__(self, kind, x, y):
        s = OBSTACLES[kind]
        self.kind = kind
        self.nombre = s["nombre"]
        self.body = s["body"]
        self.accent = s["accent"]
        self.max_hp = float(s["hp"])
        self.hp = self.max_hp
        self.radius = s["radius"]
        self.w = s["w"]
        self.h = s["h"]
        self.coin_min = s["coin_min"]
        self.coin_max = s["coin_max"]
        self.x = float(x)
        self.y = float(y)
        self.hurt = 0.0
        self.flash = 0.0
        self.wob = random.uniform(0, math.tau)   # fase de temblor al recibir dano
        self.dead = False
        self.death_ticks = None
        self.coin_dropped = False
        # Los basureros pueden estar trampeados: sueltan gas toxico al romperse
        self.trapped = kind == "basurero" and random.random() < TRAP_CHANCE
        # Compatibilidad con melee_hit (no se mueve con knockback)
        self.knock_x = 0.0
        self.knock_y = 0.0

    @property
    def alive(self):
        return not self.dead and self.hp > 0

    def take_damage(self, amount):
        if self.dead:
            return
        self.hp -= amount
        self.hurt = 1.0
        self.flash = 1.0
        if self.hp <= 0:
            self.hp = 0
            self.dead = True
            self.death_ticks = pygame.time.get_ticks()

    def tick_timers(self, dt):
        if self.hurt > 0:
            self.hurt = max(0.0, self.hurt - dt * 3.0)
        if self.flash > 0:
            self.flash = max(0.0, self.flash - dt * 6.0)

    def draw(self, s):
        x, y = int(self.x), int(self.y)
        # --- Sprite del tileset (si hay hoja de tiles) ---
        try:
            import tiles
            img = tiles.obstacle_prop(self.kind)
        except Exception:
            tiles = None
            img = None
        if img is not None:
            w, h = img.get_size()
            # Al morir se achica y oscurece (igual que la version procedural)
            if self.dead:
                t = 1.0
                if self.death_ticks is not None:
                    t = max(0.0, 1.0 - (pygame.time.get_ticks() - self.death_ticks) / 500.0)
                if t <= 0:
                    return
                sw = max(4, int(w * t))
                sh = max(3, int(h * t))
                spr = pygame.transform.smoothscale(img, (sw, sh))
                k = int(70 + 140 * t)
                spr.fill((k, k, k, 255), special_flags=pygame.BLEND_RGBA_MULT)
                s.blit(spr, spr.get_rect(midbottom=(x, y + h // 2)))
                return
            # Temblor leve al recibir dano
            dx = int(math.sin(pygame.time.get_ticks() * 0.05 + self.wob) * self.hurt * 2)
            cx = x + dx
            sh = tiles.prop_shadow(w, h)
            s.blit(sh, sh.get_rect(center=(cx, y + h // 2 - 4)))
            spr = img
            if self.flash > 0.02:
                v = int(150 * self.flash)
                spr = img.copy()
                spr.fill((v, v, v, 0), special_flags=pygame.BLEND_RGB_ADD)
            s.blit(spr, spr.get_rect(center=(cx, y)))
            return
        # --- Dibujo procedural (sin tileset) ---
        # Sombra
        shadow = pygame.Surface((self.radius * 2 + 8, self.radius + 6), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (0, 0, 0, 80), shadow.get_rect())
        s.blit(shadow, shadow.get_rect(center=(x, y + self.h // 2 - 2)))
        # Al morir se dibuja hecho astillas (se achica y oscurece)
        if self.dead:
            t = 1.0
            if self.death_ticks is not None:
                t = max(0.0, 1.0 - (pygame.time.get_ticks() - self.death_ticks) / 500.0)
            if t <= 0:
                return
            w = max(4, int(self.w * t))
            h = max(3, int(self.h * 0.3 * t))
            col = tuple(int(c * 0.6) for c in self.body)
            pygame.draw.rect(s, col, (x - w // 2, y + self.h // 2 - h, w, h), border_radius=3)
            return
        # Temblor leve al recibir dano
        dx = int(math.sin(pygame.time.get_ticks() * 0.05 + self.wob) * self.hurt * 2)
        x += dx
        w, h = self.w, self.h
        body, accent = self.body, self.accent
        if self.kind == "caja":
            rect = pygame.Rect(x - w // 2, y - h // 2, w, h)
            pygame.draw.rect(s, body, rect, border_radius=3)
            pygame.draw.rect(s, accent, rect, width=3, border_radius=3)
            pygame.draw.line(s, accent, rect.topleft, rect.bottomright, 2)
            pygame.draw.line(s, accent, rect.topright, rect.bottomleft, 2)
        elif self.kind == "carton":
            rect = pygame.Rect(x - w // 2, y - h // 2, w, h)
            pygame.draw.rect(s, body, rect, border_radius=2)
            pygame.draw.rect(s, accent, rect, width=2, border_radius=2)
            pygame.draw.line(s, accent, (x, rect.top), (x, rect.top + h // 3), 2)
        else:  # basurero
            rect = pygame.Rect(x - w // 2, y - h // 2, w, h)
            pygame.draw.rect(s, body, rect, border_radius=6)
            pygame.draw.rect(s, accent, rect, width=3, border_radius=6)
            for i in range(1, 3):
                lx = x - w // 2 + i * w // 3
                pygame.draw.line(s, accent, (lx, rect.top + 6), (lx, rect.bottom - 4), 1)
            lid = pygame.Rect(x - w // 2 - 3, rect.top - 6, w + 6, 8)
            pygame.draw.rect(s, accent, lid, border_radius=4)
            pygame.draw.rect(s, body, lid.inflate(-6, -3), border_radius=3)
        # Destello blanco al recibir dano
        if self.flash > 0.02:
            overlay = pygame.Surface((w, h), pygame.SRCALPHA)
            overlay.fill((255, 255, 255, int(150 * self.flash)))
            s.blit(overlay, (x - w // 2, y - h // 2))


# ============================================================================
# NPC: personaje amistoso (estatico). Algunos son tiendas ("mercader").
# ============================================================================
class NPC:
    def __init__(self, tipo, x, y):
        self.tipo = tipo
        self.data = NPCS[tipo]
        self.x = float(x)
        self.y = float(y)
        self.radius = 16
        self.t = random.uniform(0, math.tau)   # para el balanceo del globo

    @property
    def tienda(self):
        return self.data.get("tienda", False)

    @property
    def criador(self):
        # True si este NPC abre el Criadero (crianza de animales)
        return self.data.get("criador", False)

    @property
    def herrero(self):
        # True si este NPC abre la Herreria (mejoras permanentes)
        return self.data.get("herrero", False)

    @property
    def portero(self):
        # True si este NPC te manda al modo aventura (dungeon)
        return self.data.get("portero", False)

    @property
    def nombre(self):
        return self.data.get("nombre", "NPC")

    def update(self, dt):
        self.t += dt * 3.0
