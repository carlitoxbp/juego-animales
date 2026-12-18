# ============================================================================
# assets.py - CARGA DE IMAGENES PERSONALIZADAS (sprites y mapas)
# ----------------------------------------------------------------------------
# Busca imagenes que el usuario puso en assets/ y las carga:
#   assets/animales/   -> sprites de animales (reemplazan el dibujo procedural)
#   assets/mapas/      -> fondos/muros y TILESET.* (piso, muros y decoraciones)
#
# Formatos de nombre aceptados para un animal "callejero":
#   - assets/animales/callejero.png                (un solo frame)
#   - assets/animales/callejero_1.png, _2.png ...  (varios frames, animacion)
#   - assets/animales/callejero/1.png, 2.png ...   (carpeta con frames)
# ============================================================================

import os
import pygame
import settings

# --- Rutas base dentro del proyecto ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS_DIR = os.path.join(BASE_DIR, "assets")
ANIMALS_DIR = os.path.join(ASSETS_DIR, "animales")
MAPS_DIR = os.path.join(ASSETS_DIR, "mapas")

# --- Caches para no recargar imagenes de disco ---
_animal_cache = {}
_dir_cache = {}     # cache de frames por (kind, direccion)
_map_cache = {}
_tileset_cache = {}  # cache del tileset por zona (None si no hay)


def ensure_dirs():
    # Crea assets/animales y assets/mapas si no existen
    os.makedirs(ANIMALS_DIR, exist_ok=True)
    os.makedirs(MAPS_DIR, exist_ok=True)


def _has_display():
    # Solo se puede hacer convert_alpha() si hay pantalla inicializada
    return pygame.display.get_surface() is not None


def load_image(path):
    # Carga una imagen; devuelve None si falla
    try:
        img = pygame.image.load(path)
    except pygame.error:
        return None
    if _has_display():
        img = img.convert_alpha()   # optimiza y respeta el canal alfa
    return img


# --- Extensiones de imagen aceptadas ---
IMG_EXTS = (".png", ".bmp", ".jpg", ".jpeg", ".gif")

# --- Nombres de las subcarpetas de direccion dentro de assets/animales/<kind>/ ---
DIRS = ("arriba", "abajo", "izquierda", "derecha")

# --- Subcarpetas de ESTADOS especiales (ataque, daño recibido, muerte) ---
STATES = ("daño", "dañorecibido", "muerte")


def _numbered(folder, exts):
    # Lista ordenada de archivos de una carpeta con ciertas extensiones.
    # Ordena por el NUMERO inicial del nombre (1,2,...,10) y no alfabeticamente,
    # asi 2.png va antes que 10.png.
    entries = []
    for name in os.listdir(folder):
        low = name.lower()
        if not low.endswith(exts):
            continue
        digits = "".join(ch for ch in os.path.splitext(low)[0] if ch.isdigit())
        key = (int(digits) if digits else 10 ** 9, low)
        entries.append((key, os.path.join(folder, name)))
    entries.sort(key=lambda e: e[0])
    return [path for _, path in entries]


# ============================================================================
# custom_animal_frames: devuelve la lista de frames personalizados de un animal.
# Si no hay ninguno, devuelve []. El resultado se cachea.
# Orden de busqueda: carpeta -> archivo unico -> archivos numerados _1.._N.
# ============================================================================
def custom_animal_frames(kind):
    if kind in _animal_cache:
        return _animal_cache[kind]
    frames = None
    # --- 1) Carpeta assets/animales/<kind>/ con frames ---
    folder = os.path.join(ANIMALS_DIR, kind)
    if os.path.isdir(folder):
        files = _numbered(folder, (".png", ".bmp", ".jpg", ".jpeg", ".gif"))
        if files:
            frames = [load_image(f) for f in files]
            frames = [f for f in frames if f is not None]
    # --- 2) Un solo archivo assets/animales/<kind>.png ---
    if frames is None:
        candidates = [os.path.join(ANIMALS_DIR, kind + ext) for ext in
                      (".png", ".bmp", ".jpg", ".jpeg", ".gif")]
        single = next((c for c in candidates if os.path.isfile(c)), None)
        if single:
            img = load_image(single)
            frames = [img] if img is not None else None
    # --- 3) Archivos numerados assets/animales/<kind>_N.png (ordenados) ---
    if frames is None:
        numbered = []
        for name in os.listdir(ANIMALS_DIR):
            low = name.lower()
            if low.startswith(kind + "_") and low.endswith(".png"):
                mid = low[len(kind) + 1:-4]
                if mid.isdigit():
                    numbered.append((int(mid), os.path.join(ANIMALS_DIR, name)))
        numbered.sort()
        if numbered:
            frames = [load_image(p) for _, p in numbered]
            frames = [f for f in frames if f is not None]
    # --- 4) Sin custom ---
    if frames is None:
        frames = []
    _animal_cache[kind] = frames
    return frames


def has_custom_animal(kind):
    # True si hay al menos un frame personalizado cargado
    return len(custom_animal_frames(kind)) > 0


# ============================================================================
# custom_animal_frames_dir: frames de UNA direccion concreta.
# Carpeta: assets/animales/<kind>/<direccion>/1.png, 2.png ...
# <direccion> es "arriba", "abajo", "izquierda" o "derecha".
# ============================================================================
def custom_animal_frames_dir(kind, direction):
    key = (kind, direction)
    if key in _dir_cache:
        return _dir_cache[key]
    frames = []
    if direction:
        folder = os.path.join(ANIMALS_DIR, kind, direction)
        if os.path.isdir(folder):
            paths = _numbered(folder, IMG_EXTS)
            frames = [load_image(p) for p in paths]
            frames = [f for f in frames if f is not None]
    _dir_cache[key] = frames
    return frames


def has_direction_folders(kind):
    # True si el animal tiene alguna subcarpeta de direccion (arriba/abajo/...)
    for d in DIRS:
        if os.path.isdir(os.path.join(ANIMALS_DIR, kind, d)):
            return True
    return False


def has_state_folders(kind):
    # True si el animal tiene alguna subcarpeta de estado (daño/dañorecibido/muerte)
    for s in STATES:
        if os.path.isdir(os.path.join(ANIMALS_DIR, kind, s)):
            return True
    return False


def custom_animal_icon(kind):
    # Icono del animal (para menus y HUD): assets/animales/<kind>/icono/1.png
    # Si no existe, usa assets/animales/<kind>.png (un solo archivo).
    folder = os.path.join(ANIMALS_DIR, kind, "icono")
    if os.path.isdir(folder):
        paths = _numbered(folder, IMG_EXTS)
        if paths:
            return load_image(paths[0])
    for ext in IMG_EXTS:
        path = os.path.join(ANIMALS_DIR, kind + ext)
        if os.path.isfile(path):
            return load_image(path)
    return None


# ============================================================================
# custom_map_image: imagen de mapa (background / muro) por zona.
#   slot -> "fondo" o "muro"
# Solo funciona si settings.DEV_MODE es True. Resultado cacheado.
# ============================================================================
def custom_map_image(slot):
    if not settings.DEV_MODE:
        return None
    zone = settings.ZONE
    key = (zone, slot)
    if key in _map_cache:
        return _map_cache[key]
    img = None
    for ext in (".png", ".bmp", ".jpg", ".jpeg"):
        path = os.path.join(MAPS_DIR, f"{zone}_{slot}{ext}")
        if os.path.isfile(path):
            img = load_image(path)
            break
    _map_cache[key] = img
    return img


# ============================================================================
# tileset_image: hoja de tiles del mapa en assets/mapas (piso, muros y
# decoraciones). Acepta TILESET.* o roguelikeCity*.*. Cacheado por zona.
# ============================================================================
def tileset_image():
    zone = settings.ZONE
    if zone in _tileset_cache:
        return _tileset_cache[zone]
    img = None
    try:
        entries = sorted(os.listdir(MAPS_DIR))
    except OSError:
        entries = []
    names = []
    for name in entries:
        stem, ext = os.path.splitext(name)
        low = stem.lower()
        if ext.lower() not in (".png", ".jpg", ".jpeg", ".bmp"):
            continue
        if low == "tileset":
            names.insert(0, name)   # prioridad a TILESET.*
        elif low.startswith("roguelikecity"):
            names.append(name)
    for name in names:
        img = load_image(os.path.join(MAPS_DIR, name))
        if img is not None:
            break
    _tileset_cache[zone] = img
    return img


def reload_all():
    # Vacia las caches (util tras cambiar archivos en caliente)
    _animal_cache.clear()
    _dir_cache.clear()
    _map_cache.clear()
    _tileset_cache.clear()
