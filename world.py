# ============================================================================
# world.py - GENERACION DEL MAPA (mazmorra de habitaciones)
# ----------------------------------------------------------------------------
# El mapa es una grilla de "Room" (habitaciones) conectadas. Se genera al azar
# un recorrido tipo laberinto, se calcula la profundidad de cada sala con BFS
# y se marca la mas lejana como sala del JEFE.
# ============================================================================

import random
from settings import (WIDTH, HEIGHT, WALL_T, STREET_POOL, NPCS, DUNGEON_NPCS,
                      OBSTACLES, OBSTACLE_COUNT_MIN, OBSTACLE_COUNT_MAX)

# --- Direcciones cardinales en la grilla (dx, dy) ---
DIRS = {
    "norte": (0, -1),
    "sur": (0, 1),
    "oeste": (-1, 0),
    "este": (1, 0),
}
# --- Direccion opuesta (para conectar puertas en ambos sentidos) ---
OPP = {"norte": "sur", "sur": "norte", "oeste": "este", "este": "oeste"}


# ============================================================================
# Room: una habitacion de la mazmorra.
# ============================================================================
class Room:
    def __init__(self, gx, gy):
        self.gx = gx              # posicion en la grilla (x)
        self.gy = gy              # posicion en la grilla (y)
        self.neighbors = {}       # {direccion: (gx, gy)} habitaciones vecinas
        self.enemies = []         # lista de enemigos de la sala
        self.npcs = []            # NPCs de la sala (mercader, viajero...)
        self.coins = []           # monedas caidas en el piso de la sala
        self.pickups = []         # piedras y palos para que el humano lance
        self.obstacles = []       # obstaculos destructibles (cajas, basureros...)
        self.spawned = False      # ya se generaron sus enemigos?
        self.cleared = True       # la sala esta limpia (sin enemigos)?
        self.start = False        # es la sala inicial?
        self.boss = False         # es la sala del jefe?
        self.depth = 0            # distancia desde el inicio (en salas)

    # --- Genera los enemigos de la sala (una sola vez) ---
    def spawn(self):
        if self.spawned:
            return
        self.spawned = True

        # Area jugable (dentro de las paredes)
        pr = (WALL_T, WALL_T, WIDTH - 2 * WALL_T, HEIGHT - 2 * WALL_T)
        placed = []

        # --- Obstaculos destructibles (aparecen tambien en la sala inicial) ---
        # Las piedras/palos NO aparecen en el piso: solo pueden salir con
        # cierta probabilidad al romper cajas o basureros (ver game.py).
        from entities import Obstacle
        obs_count = random.randint(OBSTACLE_COUNT_MIN, OBSTACLE_COUNT_MAX)
        door_spots = [door_rect(side) for side in self.neighbors]
        for _ in range(obs_count):
            kind = random.choice(list(OBSTACLES.keys()))
            r = OBSTACLES[kind]["radius"]
            x = y = None
            for _ in range(40):
                cx = random.uniform(pr[0] + 50 + r, pr[0] + pr[2] - 50 - r)
                cy = random.uniform(pr[1] + 50 + r, pr[1] + pr[3] - 50 - r)
                # Lejos del centro (spawn del jugador), de puertas y de otros cuerpos
                if (cx - WIDTH / 2) ** 2 + (cy - HEIGHT / 2) ** 2 <= 140 ** 2:
                    continue
                if any(dr[0] - 30 < cx < dr[0] + dr[2] + 30 and
                       dr[1] - 30 < cy < dr[1] + dr[3] + 30 for dr in door_spots):
                    continue
                if all((cx - px) ** 2 + (cy - py) ** 2 > (r + 55) ** 2 for px, py in placed):
                    x, y = cx, cy
                    break
            if x is None:
                continue
            placed.append((x, y))
            self.obstacles.append(Obstacle(kind, x, y))

        # La sala inicial nunca tiene enemigos
        if self.start:
            self.cleared = True
            return
        # Cantidad de enemigos sube con la profundidad
        count = random.randint(2, 4) + min(3, self.depth // 2)
        kinds = [random.choice(STREET_POOL) for _ in range(count)]
        if self.boss:
            kinds.append("mastin")   # el jefe es un mastin
        from entities import Enemy
        # Coloca cada enemigo sin que se superpongan ni aparezcan sobre el jugador
        for i, kind in enumerate(kinds):
            is_boss = self.boss and i == len(kinds) - 1
            for _ in range(30):
                x = random.uniform(pr[0] + 60, pr[0] + pr[2] - 60)
                y = random.uniform(pr[1] + 60, pr[1] + pr[3] - 60)
                # Lejos del centro (donde suele estar el jugador) y de otros enemigos
                if (x - WIDTH / 2) ** 2 + (y - HEIGHT / 2) ** 2 > 130 ** 2:
                    if all((x - px) ** 2 + (y - py) ** 2 > 70 ** 2 for px, py in placed):
                        break
            placed.append((x, y))
            self.enemies.append(Enemy(kind, x, y, depth=self.depth, boss=is_boss))

        # --- NPCs: la sala inicial siempre tiene un mercader; el resto, a veces ---
        from entities import NPC
        if self.start:
            npc_types = ["mercader"]
        elif random.random() < 0.55:
            npc_types = [random.choice(DUNGEON_NPCS)]
        else:
            npc_types = []
        for tipo in npc_types:
            for _ in range(30):
                x = random.uniform(pr[0] + 60, pr[0] + pr[2] - 60)
                y = random.uniform(pr[1] + 60, pr[1] + pr[3] - 60)
                # Lejos del centro y de los demas cuerpos ya colocados
                if (x - WIDTH / 2) ** 2 + (y - HEIGHT / 2) ** 2 > 120 ** 2:
                    if all((x - px) ** 2 + (y - py) ** 2 > 90 ** 2 for px, py in placed):
                        break
            placed.append((x, y))
            self.npcs.append(NPC(tipo, x, y))

        self.cleared = False

    # --- Enemigos vivos ---
    def living(self):
        return [e for e in self.enemies if e.alive]

    # --- Recalcula si la sala esta limpia ---
    def refresh(self):
        self.cleared = len(self.living()) == 0


# --- door_rect: rectangulo de la puerta segun el lado (para detectar salida) ---
def door_rect(side):
    if side == "norte":
        return (WIDTH // 2 - 76, WALL_T, 152, 62)
    if side == "sur":
        return (WIDTH // 2 - 76, HEIGHT - WALL_T - 62, 152, 62)
    if side == "oeste":
        return (WALL_T, HEIGHT // 2 - 76, 62, 152)
    return (WIDTH - WALL_T - 62, HEIGHT // 2 - 76, 62, 152)


# ============================================================================
# generate: crea el mapa completo.
#   num_rooms -> cuantas habitaciones
#   seed      -> semilla para reproducibilidad (opcional)
# Devuelve (rooms, start): diccionario {(gx,gy): Room} y la coordenada inicial.
# ============================================================================
def generate(num_rooms=6, seed=None):
    if seed is not None:
        random.seed(seed)
    rooms = {}
    start = (0, 0)
    rooms[start] = Room(*start)
    rooms[start].start = True
    rooms[start].depth = 0
    # --- Crecimiento aleatorio: agrega salas vecinas hasta llegar a num_rooms ---
    frontier = [start]
    guard = 0
    while len(rooms) < num_rooms and guard < 4000:
        guard += 1
        base = random.choice(list(rooms.keys()))
        dname = random.choice(list(DIRS.keys()))
        dx, dy = DIRS[dname]
        nb = (base[0] + dx, base[1] + dy)
        if nb in rooms:
            continue
        rooms[nb] = Room(*nb)
        rooms[base].neighbors[dname] = nb     # conecta base -> nb
        rooms[nb].neighbors[OPP[dname]] = base  # y nb -> base (bidireccional)
    # --- Calcula profundidades y elige la sala mas lejana como jefe ---
    _bfs_depths(rooms, start)
    farthest = max(rooms.values(), key=lambda r: (r.depth, abs(r.gx) + abs(r.gy)))
    farthest.boss = True
    return rooms, start


# --- _bfs_depths: recorrido en anchura para asignar "depth" a cada sala ---
def _bfs_depths(rooms, start):
    seen = {start: 0}
    queue = [start]
    while queue:
        cur = queue.pop(0)
        for nb in rooms[cur].neighbors.values():
            if nb not in seen:
                seen[nb] = seen[cur] + 1
                queue.append(nb)
    for coord, d in seen.items():
        rooms[coord].depth = d


# --- spawn_pos_for_entry: donde aparece el jugador al ENTRAR por un lado ---
# ENTRY_GAP debe ser MAYOR que el alto/ancho de la puerta (62) para que el
# jugador NO aparezca dentro del area de la puerta. Si cae dentro, la sala
# de destino lo vuelve a empujar de inmediato (rebote entre salas).
ENTRY_GAP = 96


def spawn_pos_for_entry(side):
    if side == "norte":
        return (WIDTH // 2, WALL_T + ENTRY_GAP)
    if side == "sur":
        return (WIDTH // 2, HEIGHT - WALL_T - ENTRY_GAP)
    if side == "oeste":
        return (WALL_T + ENTRY_GAP, HEIGHT // 2)
    return (WIDTH - WALL_T - ENTRY_GAP, HEIGHT // 2)


# ============================================================================
# LOBBY: sala-hub fija (sin enemigos ni puertas) con los NPCs de servicios.
#   El jugador aparece en el centro (lo coloca game.enter_lobby) y los NPCs
#   quedan alrededor, fuera del alcance de interaccion para tener que caminar.
# ============================================================================
def make_lobby():
    room = Room(0, 0)
    room.start = True
    room.spawned = True     # ya "generada": spawn() no hace nada
    room.cleared = True
    room.depth = 0
    from entities import NPC
    layout = [
        ("criador",  WIDTH * 0.28, HEIGHT * 0.34),
        ("herrero",  WIDTH * 0.72, HEIGHT * 0.34),
        ("mercader", WIDTH * 0.28, HEIGHT * 0.66),
        ("portero",  WIDTH * 0.72, HEIGHT * 0.66),
    ]
    for tipo, x, y in layout:
        room.npcs.append(NPC(tipo, x, y))
    return room
