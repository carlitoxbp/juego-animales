# ============================================================================
# settings.py - CONFIGURACION GLOBAL DEL JUEGO
# ----------------------------------------------------------------------------
# Aca se definen los numeros y colores que usa TODO el juego (ventana, colores,
# estadisticas de cada animal, tamano del equipo, etc). Si queres cambiar algo
# de balance o del look, casi siempre se toca este archivo.
# ============================================================================

# --- Ventana y bucle principal ---
WIDTH = 960          # ancho de la ventana en pixeles
HEIGHT = 640         # alto de la ventana en pixeles
FPS = 60             # cuadros por segundo objetivo
TITLE = "Fauna Callejera"   # titulo de la ventana

# --- Paleta de colores (tuplas RGB) ---
BG = (24, 22, 30)           # color de fondo general
FLOOR = (60, 56, 68)        # piso de la habitacion
FLOOR_ALT = (60, 56, 68)    # piso alterno (patron de damero suave)
WALL = (32, 30, 40)         # paredes
WALL_EDGE = (48, 45, 58)    # borde/relieve de las paredes
DOOR = (196, 158, 74)       # puertas
DOOR_DARK = (120, 96, 44)   # sombra de las puertas
TEXT = (236, 236, 242)      # texto normal
TEXT_DIM = (150, 148, 160)  # texto apagado (ayuda, secundario)
WHITE = (246, 246, 250)     # blanco casi puro
HP_BACK = (40, 40, 48)      # fondo de las barras de vida
HP_RED = (216, 74, 74)      # barra de vida de enemigos
HP_GREEN = (96, 200, 112)   # barra de vida del jugador
HP_ALLY = (96, 176, 240)    # barra de vida de los aliados
GOLD = (238, 200, 96)       # dorado (resaltados, seleccion)

# --- Geometria ---
WALL_T = 26                 # grosor de las paredes (en px)

# --- Modo desarrollo ---
# DEV_MODE=True -> permite cargar imagenes de mapa desde assets/mapas.
# Ponelo en False para el juego "final" (no usa esos assets de prueba).
DEV_MODE = True
ZONE = "calle"              # zona actual; elige que imagenes de mapa cargar

# --- Zona jugable (area dentro de las paredes) ---
import pygame
PLAY_RECT = pygame.Rect(WALL_T, WALL_T, WIDTH - 2 * WALL_T, HEIGHT - 2 * WALL_T)

# --- Camara que sigue al personaje controlado (humano o animal) ---
CAM_ZOOM = 1.5               # aumento de la vista (1 = se ve toda la sala)
CAM_ZOOM_PULSO = 0.10        # cuanto se abre la camara al cambiar de control
CAM_SMOOTH = 8.0             # velocidad de seguimiento normal
CAM_TRANSITION = 0.55        # duracion (s) de la transicion al cambiar de control

# ============================================================================
# ANIMALS: catalogo de todos los animales del juego.
# Cada animal es un dict con:
#   nombre     -> nombre visible
#   shape      -> forma que dibuja sprites.py/art.py (dog, cat, bird, fish...)
#   hp         -> vida maxima
#   speed      -> velocidad de movimiento (px/s)
#   damage     -> dano por golpe
#   radius     -> radio de colision/dibujo
#   reach      -> alcance del ataque (melee) o distancia (ranged)
#   cooldown   -> segundos entre ataques
#   ranged     -> True si ataca a distancia (dispara proyectiles)
#   proj_speed -> velocidad del proyectil (si ranged)
#   body/accent-> colores base y de acento del sprite
#   desc       -> descripcion para la pantalla de seleccion
#   dash       -> (heredado) el dash ya no depende de este flag: lo tienen
#                 todas las formas animales y el humano no (Player.set_form)
# ============================================================================
ANIMALS = {
    # --- Humanos jugables: el personaje base. No tienen dash (solo corren).
    #     Si el jugador tiene animales, en la incursion toma la forma del
    #     primer aliado vivo; en el lobby siempre vuelve a ser humano. ---
    "hombre": dict(
        nombre="Hombre", shape="human_m",
        hp=120, speed=212, damage=30, radius=15, reach=64, cooldown=0.40,
        ranged=False, proj_speed=0, body=(232, 190, 150), accent=(86, 118, 176),
        desc="Humano. Corre y pelea, pero no puede usar el dash.",
    ),
    "mujer": dict(
        nombre="Mujer", shape="human_f",
        hp=116, speed=220, damage=28, radius=15, reach=62, cooldown=0.38,
        ranged=False, proj_speed=0, body=(238, 198, 162), accent=(186, 92, 126),
        desc="Humana. Corre y pelea, pero no puede usar el dash.",
    ),
    # --- Perro callejero: equilibrado, el "heroe" por defecto ---
    "callejero": dict(
        nombre="Perro Callejero", shape="dog",
        hp=130, speed=205, damage=38, radius=15, reach=66, cooldown=0.40,
        ranged=False, proj_speed=0, body=(170, 122, 76), accent=(98, 68, 42),
        dash=True,
        desc="Fiel y equilibrado. Buen dano y buen aguante. Dash [SHIFT].",
    ),
    # --- Galgo: rapidisimo, fragil ---
    "galgo": dict(
        nombre="Galgo", shape="dog",
        hp=95, speed=268, damage=15, radius=14, reach=58, cooldown=0.26,
        ranged=False, proj_speed=0, body=(208, 182, 138), accent=(122, 98, 66),
        dash=True,
        desc="Rapidisimo y ataca seguido, pero es fragil. Dash [SHIFT].",
    ),
    # --- Mastin: tanque lento y fuerte (tambien es el jefe) ---
    "mastin": dict(
        nombre="Mastin", shape="dog",
        hp=195, speed=152, damage=27, radius=18, reach=74, cooldown=0.62,
        ranged=False, proj_speed=0, body=(122, 112, 106), accent=(72, 66, 62),
        dash=True,
        desc="Tanque lento. Sus golpes son devastadores. Dash [SHIFT].",
    ),
    # --- Gato: agil ---
    "gato": dict(
        nombre="Gato", shape="cat",
        hp=95, speed=252, damage=14, radius=14, reach=54, cooldown=0.30,
        ranged=False, proj_speed=0, body=(152, 152, 162), accent=(92, 92, 104),
        desc="Agil y escurridizo.",
    ),
    # --- Rata: chica y rapida, enemigo comun ---
    "rata": dict(
        nombre="Rata", shape="rat",
        hp=58, speed=258, damage=10, radius=11, reach=44, cooldown=0.34,
        ranged=False, proj_speed=0, body=(112, 106, 116), accent=(72, 68, 78),
        desc="Pequena, rapida y molesta.",
    ),
    # --- Paloma: ataca a distancia ---
    "paloma": dict(
        nombre="Paloma", shape="bird",
        hp=40, speed=250, damage=13, radius=13, reach=300, cooldown=1.0,
        ranged=True, proj_speed=380, body=(180, 180, 190), accent=(100, 100, 116),
        desc="Vuela y lanza picotazos a distancia.",
    ),
    # --- Gallina: animal de campo ---
    "gallina": dict(
        nombre="Gallina", shape="hen",
        hp=50, speed=178, damage=12, radius=13, reach=50, cooldown=0.45,
        ranged=False, proj_speed=0, body=(238, 236, 230), accent=(214, 78, 62),
        desc="Animal de campo.",
    ),
    # --- Cerdo: tanque de campo ---
    "cerdo": dict(
        nombre="Cerdo", shape="pig",
        hp=210, speed=128, damage=24, radius=20, reach=70, cooldown=0.70,
        ranged=False, proj_speed=0, body=(232, 168, 178), accent=(196, 122, 138),
        desc="Animal de campo.",
    ),
    # --- Pez: ataca a distancia ---
    "pez": dict(
        nombre="Pez", shape="fish",
        hp=50, speed=226, damage=14, radius=14, reach=320, cooldown=0.9,
        ranged=True, proj_speed=340, body=(92, 168, 214), accent=(52, 112, 156),
        desc="Habita rios y mares.",
    ),
    # --- Ave: ataca a distancia ---
    "ave": dict(
        nombre="Ave", shape="bird",
        hp=55, speed=262, damage=13, radius=13, reach=320, cooldown=0.85,
        ranged=True, proj_speed=400, body=(120, 150, 210), accent=(70, 96, 150),
        desc="Senora del cielo.",
    ),
}

# --- Personajes humanos con los que empieza el jugador (eleccion inicial) ---
HUMANS = ("hombre", "mujer")

# --- Banda inicial del jugador (personajes jugables) ---
GANG = ["hombre", "mujer"]

# --- Animales que pueden aparecer como enemigos en la zona "calle" ---
STREET_POOL = ["rata", "rata", "gato", "paloma", "callejero"]

# --- Reglas de captura ---
TEAM_MAX = 4            # maximo de animales en tu equipo
CAPTURE_RANGE = 78      # distancia a la que podes capturar (px)
CAPTURE_HP_FRAC = 0.5  # hay que bajarle la vida a este % (o menos) para capturar

# ============================================================================
# DASH - habilidad activa de los perros (tecla SHIFT o Q)
#   Embestida rapida: dano en el impacto + invulnerabilidad breve
# ============================================================================
DASH_COOLDOWN = 1.0     # segundos hasta poder volver a dasear
DASH_TIME = 0.16        # duracion del dash (s)
DASH_SPEED = 820        # velocidad de la embestida (px/s)
DASH_DAMAGE = 64        # dano de la embestida
DASH_KNOCK = 300        # empuje que aplica a lo que golpea
DASH_REACH = 16         # px extra de radio para impactar
DASH_INVULN = 0.6      # invulnerabilidad extra tras el dash (s)

# ============================================================================
# PIEDRAS Y PALOS - compensacion del humano por no tener dash.
#   Solo el humano puede recogerlos del piso y lanzarlos (clic derecho o F).
#   Salen SOLO con poca probabilidad al romper cajas o basureros (dificil de
#   farmear). Se guardan en el inventario del humano y se pierden al empezar
#   una partida nueva.
# ============================================================================
THROW_MAX_STONES = 5       # maximo de piedras que puede cargar el humano
THROW_MAX_STICKS = 4       # maximo de palos que puede cargar el humano
THROW_COOLDOWN = 0.45      # segundos entre lanzamientos
THROW_STONE_DAMAGE = 100   # dano de una piedra
THROW_STONE_SPEED = 560    # velocidad de la piedra (px/s)
THROW_STONE_RADIUS = 6     # tamano de la piedra al volar
THROW_STONE_KNOCK = 190    # empuje de la piedra al impactar
THROW_STICK_DAMAGE = 100   # dano de un palo
THROW_STICK_SPEED = 690    # velocidad del palo (px/s)
THROW_STICK_RADIUS = 5     # radio de colision del palo
THROW_STICK_KNOCK = 90     # empuje del palo al impactar
PICKUP_RADIUS = 10         # radio para recoger una piedra/palo del piso
THROW_DROP_CHANCE = 0.12   # probabilidad por obstaculo roto de soltar piedra/palo

# ============================================================================
# VISTA PREVIA DE LA PUERTA - al acercarte a una puerta abierta se ve una
#   miniatura de la sala vecina (con sus enemigos) antes de cruzar.
# ============================================================================
DOOR_PEEK_DIST = 100   # distancia al centro de la puerta para mostrar la vista

# ============================================================================
# PAUSA DE REACCION - al entrar a una sala los enemigos se quedan quietos
#   unos instantes para que el jugador tenga tiempo de reaccionar.
#   Aplica a todos los enemigos de la sala, incluido el jefe.
# ============================================================================
ENEMY_REACT_TIME = 0.8  # segundos que los enemigos esperan al entrar a una sala

# ============================================================================
# HABILIDAD DEL JEFE - se detiene a cargar y lanza un proyectil al jugador
# ============================================================================
BOSS_CHARGE_MIN = 0.5   # tiempo minimo de carga (s)
BOSS_CHARGE_MAX = 1.0   # tiempo maximo de carga (s)
BOSS_ABILITY_CD = 0.5   # enfriamiento entre usos (s)
BOSS_ABILITY_RANGE = 460  # solo la usa si el jugador esta dentro de esta distancia
BOSS_ABILITY_MIN = 120  # ...y fuera de esta otra (a corta distancia pelea a melee)
BOSS_SHOT_DAMAGE = 50   # dano del proyectil del jefe
BOSS_SHOT_SPEED = 330   # velocidad del proyectil (px/s)
BOSS_SHOT_SIZE = 10     # radio del proyectil
BOSS_SHOT_COLOR = (255, 96, 64)   # color del proyectil (naranja/rojo)

# ============================================================================
# ECONOMIA (monedas) - los enemigos sueltan monedas al morir
# ============================================================================
COIN_RADIUS = 7             # tamano de la moneda
COIN_MAGNET = 95            # distancia a la que la moneda se acerca al jugador
COIN_MIN = 5                # monedas minimas por enemigo comun
COIN_MAX = 20                # monedas maximas por enemigo comun
BOSS_COINS = 200             # monedas que suelta el jefe

# ============================================================================
# OBSTACULOS: cajas, cartones y basureros destructibles.
#   Tienen colision (no se pueden atravesar), se destruyen con golpes o
#   proyectiles y sueltan monedas aleatorias al romperse.
#   radius     -> radio de colision (circulo)
#   hp         -> vida necesaria para destruirlos
#   w, h       -> tamano aproximado para el dibujo
#   body/accent-> colores
#   coin_min/max -> monedas que sueltan al romperse
# ============================================================================
OBSTACLES = {
    "caja": dict(
        nombre="Caja", radius=20, hp=18, w=40, h=36,
        body=(168, 118, 62), accent=(110, 74, 38),
        coin_min=1, coin_max=3,
    ),
    "carton": dict(
        nombre="Carton", radius=17, hp=18, w=34, h=28,
        body=(198, 168, 122), accent=(148, 120, 78),
        coin_min=1, coin_max=3,
    ),
    "basurero": dict(
        nombre="Basurero", radius=19, hp=45, w=36, h=40,
        body=(128, 134, 142), accent=(82, 88, 96),
        coin_min=2, coin_max=4,
    ),
}
OBSTACLE_COUNT_MIN = 2      # obstaculos minimos por sala
OBSTACLE_COUNT_MAX = 5      # obstaculos maximos por sala

# ============================================================================
# TRAMPAS en los basureros: algunos estan "trampeados" con gas toxico.
#   Al destruirlos sueltan un golpe pequeño a quien este cerca y, si el
#   jugador esta dentro del radio, queda ENVENENADO (pierde vida poco a poco).
# ============================================================================
TRAP_CHANCE = 0.5       # probabilidad de que un basurero este trampeado
TRAP_RADIUS = 95        # radio del gas toxico al romperse (px)
TRAP_DAMAGE = 7         # golpe pequeño al romperse (a los cuerpos cercanos)
POISON_TIME = 1.0       # duracion del veneno (s)
POISON_TICK = 0.5       # cada cuanto hace dano el veneno (s)
POISON_DAMAGE = 10      # vida que quita cada tick de veneno

# ============================================================================
# REDUCCION DE DANO DEL JEFE segun los aliados del jugador.
#   Cuantos mas aliados vivos tengas, mas aguanta el jefe (hasta un tope).
# ============================================================================
BOSS_DR_PER_ALLY = 0.06   # +5% de reduccion por cada aliado vivo
BOSS_DR_MAX = 0.40        # tope maximo de reduccion (40%)

# ============================================================================
# SALTO DEL JEFE (habilidad anti-aliados).
#   Si hay aliados vivos, el jefe se eleva y cae sobre uno de ellos: golpea
#   en area y hace MUCHO mas dano a los aliados (los puede matar). A medida
#   que mata aliados baja su reduccion de dano, que se va "normalizando".
# ============================================================================
BOSS_JUMP_CD = 4.0           # enfriamiento entre saltos (s)
BOSS_JUMP_WINDUP = 0.7       # tiempo de aviso antes de caer (s)
BOSS_JUMP_RANGE = 520        # solo salta si hay un aliado a esta distancia o menos (px)
BOSS_JUMP_RADIUS = 95        # radio del golpe al aterrizar (px)
BOSS_JUMP_DAMAGE = 60        # dano del golpe al jugador
BOSS_ALLY_DAMAGE_MULT = 2.5  # multiplicador de dano a los aliados

# --- Distancia maxima para abrir una tienda haciendo clic en el NPC ---
SHOP_RANGE = 100

# ============================================================================
# NPCS: personajes no jugadores que aparecen en las salas.
#   tipo -> { nombre, body, accent, tienda(bool), texto }
# ============================================================================
NPCS = {
    "mercader": dict(
        nombre="Mercader", body=(214, 170, 96), accent=(150, 108, 52),
        tienda=True, texto="Compro y vendo de todo. ¡Pasa, pasa!",
    ),
    "viajero": dict(
        nombre="Viajero", body=(126, 168, 214), accent=(74, 104, 152),
        tienda=False, texto="Dicen que el jefe vive en la sala mas profunda...",
    ),
    # --- NPCs exclusivos del LOBBY (hub): no aparecen en el modo aventura ---
    "criador": dict(
        nombre="Criador", body=(178, 134, 214), accent=(112, 78, 152),
        criador=True, texto="Traeme dos animales y saco una cria superior.",
    ),
    "herrero": dict(
        nombre="Herrero", body=(214, 132, 96), accent=(150, 80, 52),
        herrero=True, texto="Mejoro tus estadisticas... si pagas bien obvio JA JA JA.",
    ),
    "portero": dict(
        nombre="Portero", body=(120, 190, 160), accent=(70, 132, 108),
        portero=True, texto="Listo para salir a la calle? Habla conmigo.",
    ),
}

# --- NPCs que pueden aparecer en las salas del modo aventura (dungeon) ---
DUNGEON_NPCS = ["mercader", "viajero"]

# --- Items de la tienda ---
#   key   -> que efecto aplica
#   label -> nombre visible
#   precio-> costo en monedas
#   desc  -> descripcion
SHOP_ITEMS = [
    dict(key="cura",  label="Pocion",    precio=5, desc="Restaura toda la vida"),
    dict(key="vida",  label="Vitalidad", precio=10, desc="+25 vida maxima"),
    dict(key="danio", label="Fuerza",    precio=20, desc="+2 de dano"),
    dict(key="vel",   label="Velocidad",     precio=10, desc="+18 velocidad"),
]

# ============================================================================
# CRIANZA (LOBBY) - el Criador combina DOS aliados y nace una cria mejorada.
#   Se conservan los padres; la cria ocupa un hueco libre del equipo.
#   Cada estadistica hereda lo mejor de los padres y sube un % (con variacion).
#   La "generacion" (gen) sube 1 por cria y encarece el coste.
# ============================================================================
BREED_COST_BASE = 120    # coste en oro de la primera crianza
BREED_COST_STEP = 70     # oro extra por cada generacion de los padres
BREED_HP_GAIN = 1.12     # multiplicador de vida de la cria sobre los padres
BREED_DMG_GAIN = 1.12    # multiplicador de dano de la cria
BREED_SPD_GAIN = 1.07    # multiplicador de velocidad de la cria
BREED_VAR = 0.06         # variacion aleatoria (+/-) aplicada a cada estadistica
BREED_MUTATION_CHANCE = 0.15   # probabilidad de "mutacion" (mejora extra grande)
BREED_MUTATION_MULT = 1.6      # cuanto se multiplica la mejora si muta

# ============================================================================
# HERRERIA (LOBBY) - el Herrero vende mejoras PERMANENTES del animal jugador.
#   price = base + step * nivel ; amount = cuanto sube cada compra.
#   Las mejoras se conservan entre partidas (el jugador no se recrea).
# ============================================================================
HERRERO_ITEMS = [
    dict(key="hp",    label="Coraza",    base=20, step=30, amount=25, desc="+25 vida maxima"),
    dict(key="danio", label="Garras",    base=70, step=30, amount=4,  desc="+4 daño"),
    dict(key="vel",   label="Reflejos",  base=40, step=25, amount=14, desc="+14 velocidad"),
    dict(key="dash",  label="Embestida", base=50, step=35, amount=15, desc="+15 daño de tu enbestida y +15 de empuje"),
]
