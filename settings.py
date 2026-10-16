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
FLOOR_ALT = (54, 50, 62)    # piso alterno (patron de damero suave)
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
# ============================================================================
ANIMALS = {
    # --- Perro callejero: equilibrado, el "heroe" por defecto ---
    "callejero": dict(
        nombre="Perro Callejero", shape="dog",
        hp=130, speed=205, damage=18, radius=15, reach=66, cooldown=0.40,
        ranged=False, proj_speed=0, body=(170, 122, 76), accent=(98, 68, 42),
        desc="Fiel y equilibrado. Buen dano y buen aguante.",
    ),
    # --- Galgo: rapidisimo, fragil ---
    "galgo": dict(
        nombre="Galgo", shape="dog",
        hp=95, speed=268, damage=15, radius=14, reach=58, cooldown=0.26,
        ranged=False, proj_speed=0, body=(208, 182, 138), accent=(122, 98, 66),
        desc="Rapidisimo y ataca seguido, pero es fragil.",
    ),
    # --- Mastin: tanque lento y fuerte (tambien es el jefe) ---
    "mastin": dict(
        nombre="Mastin", shape="dog",
        hp=195, speed=152, damage=27, radius=18, reach=74, cooldown=0.62,
        ranged=False, proj_speed=0, body=(122, 112, 106), accent=(72, 66, 62),
        desc="Tanque lento. Sus golpes son devastadores.",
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
        hp=58, speed=238, damage=10, radius=11, reach=44, cooldown=0.34,
        ranged=False, proj_speed=0, body=(112, 106, 116), accent=(72, 68, 78),
        desc="Pequena, rapida y molesta.",
    ),
    # --- Paloma: ataca a distancia ---
    "paloma": dict(
        nombre="Paloma", shape="bird",
        hp=70, speed=250, damage=13, radius=13, reach=300, cooldown=1.0,
        ranged=True, proj_speed=380, body=(180, 180, 190), accent=(100, 100, 116),
        desc="Vuela y lanza picotazos a distancia.",
    ),
    # --- Gallina: animal de campo ---
    "gallina": dict(
        nombre="Gallina", shape="hen",
        hp=80, speed=178, damage=12, radius=13, reach=50, cooldown=0.45,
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
        hp=90, speed=226, damage=14, radius=14, reach=320, cooldown=0.9,
        ranged=True, proj_speed=340, body=(92, 168, 214), accent=(52, 112, 156),
        desc="Habita rios y mares.",
    ),
    # --- Ave: ataca a distancia ---
    "ave": dict(
        nombre="Ave", shape="bird",
        hp=75, speed=262, damage=13, radius=13, reach=320, cooldown=0.85,
        ranged=True, proj_speed=400, body=(120, 150, 210), accent=(70, 96, 150),
        desc="Senora del cielo.",
    ),
}

# --- Banda inicial del jugador (animales que empiezan contigo) ---
GANG = ["galgo", "callejero", "mastin"]

# --- Animales que pueden aparecer como enemigos en la zona "calle" ---
STREET_POOL = ["rata", "rata", "gato", "paloma", "callejero"]

# --- Reglas de captura ---
TEAM_MAX = 4            # maximo de animales en tu equipo
CAPTURE_RANGE = 58      # distancia a la que podes capturar (px)
CAPTURE_HP_FRAC = 0.35  # hay que bajarle la vida a este % (o menos) para capturar

# ============================================================================
# ECONOMIA (monedas) - los enemigos sueltan monedas al morir
# ============================================================================
COIN_RADIUS = 7             # tamano de la moneda
COIN_MAGNET = 95            # distancia a la que la moneda se acerca al jugador
COIN_MIN = 1                # monedas minimas por enemigo comun
COIN_MAX = 3                # monedas maximas por enemigo comun
BOSS_COINS = 25             # monedas que suelta el jefe

# --- Distancia maxima para abrir una tienda haciendo clic en el NPC ---
SHOP_RANGE = 170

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
}

# --- Items de la tienda ---
#   key   -> que efecto aplica
#   label -> nombre visible
#   precio-> costo en monedas
#   desc  -> descripcion
SHOP_ITEMS = [
    dict(key="cura",  label="Pocion",    precio=25, desc="Restaura toda la vida"),
    dict(key="vida",  label="Vitalidad", precio=45, desc="+25 vida maxima"),
    dict(key="danio", label="Fuerza",    precio=45, desc="+2 de dano"),
    dict(key="vel",   label="Botas",     precio=40, desc="+18 velocidad"),
]
