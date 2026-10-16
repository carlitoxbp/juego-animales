# ============================================================================
# tiles.py - DIBUJO DEL ESCENARIO (piso, paredes y decoracion)
# ----------------------------------------------------------------------------
# Genera el "asfalto" de la calle, las paredes de ladrillo y objetos de adorno
# (piedritas, huesos, tapas de alcantarilla, basura, charcos).
# Si DEV_MODE esta activo y hay imagenes en assets/mapas, las usa en su lugar.
# ============================================================================

import random
import pygame
from settings import WIDTH, HEIGHT, WALL_T, PLAY_RECT

try:
    import assets
    _ASSETS = True
except Exception:
    _ASSETS = False

# --- Paleta del escenario ---
ASPHALT = (72, 70, 78)     # asfalto base
ASPHALT_D = (58, 56, 64)   # asfalto oscuro (grietas/sombras)
ASPHALT_L = (88, 86, 96)   # asfalto claro (piedritas)
PAINT = (196, 186, 120)    # pintura amarilla (no usada actualmente)
BRICK = (58, 54, 66)       # ladrillo
BRICK_D = (44, 40, 52)     # junta/mortero del ladrillo
BRICK_L = (74, 70, 84)     # ladrillo claro
_floor_tex = None          # cache de la textura del piso


# --- _fit: escala una imagen a "size" (suaviza si hay que reducir mucho) ---
def _fit(img, size):
    if img.get_width() <= size[0] and img.get_height() <= size[1]:
        return pygame.transform.scale(img, size)
    return pygame.transform.smoothscale(img, size)


# ============================================================================
# floor_texture: crea (una sola vez) la textura del piso.
# Si hay imagen personalizada en assets/mapas/calle_fondo.png, la usa.
# Si no, genera asfalto con ruido, grietas y manchas.
# ============================================================================
def floor_texture():
    global _floor_tex
    if _floor_tex is not None:
        return _floor_tex
    pr = PLAY_RECT
    # --- 1) Intentar usar imagen personalizada ---
    if _ASSETS:
        custom = assets.custom_map_image("fondo")
        if custom is not None:
            _floor_tex = _fit(custom, (pr.width, pr.height))
            return _floor_tex
    # --- 2) Generar asfalto con ruido (se hace chico y se escala) ---
    small = pygame.Surface((pr.width // 4 + 1, pr.height // 4 + 1))
    rng = random.Random(1234)   # semilla fija => siempre igual
    for y in range(small.get_height()):
        for x in range(small.get_width()):
            n = rng.randint(-10, 10)
            c = (max(0, min(255, ASPHALT[0] + n)),
                 max(0, min(255, ASPHALT[1] + n)),
                 max(0, min(255, ASPHALT[2] + n)))
            small.set_at((x, y), c)
    tex = pygame.transform.scale(small, (pr.width, pr.height))
    # --- 3) Agregar grietas y manchas oscuras ---
    rng2 = random.Random(99)
    for _ in range(26):
        x = rng2.randint(30, pr.width - 30)
        y = rng2.randint(30, pr.height - 30)
        _draw_crack(tex, x, y, rng2)
    for _ in range(10):
        x = rng2.randint(60, pr.width - 60)
        y = rng2.randint(60, pr.height - 60)
        w = rng2.randint(50, 130)
        h = rng2.randint(30, 80)
        patch = pygame.Surface((w, h), pygame.SRCALPHA)
        patch.fill((ASPHALT_D[0], ASPHALT_D[1], ASPHALT_D[2], 90))
        tex.blit(patch, (x, y))
    _floor_tex = tex
    return tex


# --- _draw_crack: dibuja una grieta quebrada (varios segmentos) ---
def _draw_crack(surf, x, y, rng, segs=5):
    px, py = x, y
    for _ in range(segs):
        nx = px + rng.randint(-22, 22)
        ny = py + rng.randint(8, 24)
        pygame.draw.line(surf, ASPHALT_D, (px, py), (nx, ny), rng.choice([1, 1, 2]))
        px, py = nx, ny


# --- _tile_fill: repite una imagen (mosaico) para llenar un rectangulo ---
def _tile_fill(surf, img, rect):
    iw, ih = img.get_size()
    for y in range(rect.top, rect.bottom, ih):
        for x in range(rect.left, rect.right, iw):
            surf.blit(img, (x, y))


# ============================================================================
# draw_walls: dibuja los 4 muros alrededor de la habitacion.
# Con imagen personalizada (muro) o ladrillo procedural.
# ============================================================================
def draw_walls(surf):
    pr = PLAY_RECT
    # --- Version con imagen personalizada ---
    custom = assets.custom_map_image("muro") if _ASSETS else None
    if custom is not None:
        _tile_fill(surf, custom, pygame.Rect(0, 0, WIDTH, WALL_T))
        _tile_fill(surf, custom, pygame.Rect(0, HEIGHT - WALL_T, WIDTH, WALL_T))
        _tile_fill(surf, custom, pygame.Rect(0, 0, WALL_T, HEIGHT))
        _tile_fill(surf, custom, pygame.Rect(WIDTH - WALL_T, 0, WALL_T, HEIGHT))
        # sombra interior
        pygame.draw.rect(surf, (10, 9, 14), pygame.Rect(0, WALL_T - 6, WIDTH, 6))
        pygame.draw.rect(surf, (10, 9, 14), pygame.Rect(0, HEIGHT - WALL_T, WIDTH, 6))
        pygame.draw.rect(surf, (10, 9, 14), pygame.Rect(WALL_T - 6, 0, 6, HEIGHT))
        pygame.draw.rect(surf, (10, 9, 14), pygame.Rect(WIDTH - WALL_T, 0, 6, HEIGHT))
        return
    # --- Version procedural: ladrillos ---
    surf.fill(BRICK_D, (0, 0, WIDTH, WALL_T))
    surf.fill(BRICK_D, (0, HEIGHT - WALL_T, WIDTH, WALL_T))
    surf.fill(BRICK_D, (0, 0, WALL_T, HEIGHT))
    surf.fill(BRICK_D, (WIDTH - WALL_T, 0, WALL_T, HEIGHT))
    # lineas de ladrillos (alternadas)
    bw = 40
    for x in range(0, WIDTH, bw):
        offset = 0 if (x // bw) % 2 == 0 else bw // 2
        for y in range(0, WALL_T - 8, 12):
            pygame.draw.line(surf, BRICK_D, (x, y), (x + bw, y), 1)
        pygame.draw.line(surf, BRICK_D, (x, 0), (x, WALL_T), 1)
    for x in range(0, WIDTH, bw):
        pygame.draw.line(surf, BRICK_D, (x, HEIGHT - WALL_T), (x, HEIGHT), 1)
    # borde exterior claro
    surf.fill(BRICK, (0, 0, WIDTH, 4))
    surf.fill(BRICK, (0, 0, 4, HEIGHT))
    surf.fill(BRICK, (0, HEIGHT - 4, WIDTH, 4))
    surf.fill(BRICK, (WIDTH - 4, 0, 4, HEIGHT))
    # sombra interior
    pygame.draw.rect(surf, (10, 9, 14), pygame.Rect(0, WALL_T - 6, WIDTH, 6))
    pygame.draw.rect(surf, (10, 9, 14), pygame.Rect(0, HEIGHT - WALL_T, WIDTH, 6))
    pygame.draw.rect(surf, (10, 9, 14), pygame.Rect(WALL_T - 6, 0, 6, HEIGHT))
    pygame.draw.rect(surf, (10, 9, 14), pygame.Rect(WIDTH - WALL_T, 0, 6, HEIGHT))


# --- draw_floor: pinta la textura del piso en el area jugable ---
def draw_floor(surf):
    pr = PLAY_RECT
    surf.blit(floor_texture(), (pr.x, pr.y))


# ============================================================================
# Decoraciones sueltas del piso (cada una se dibuja en draw_decor).
# ============================================================================
def _bone(surf, x, y, ang, scale=1):
    # Hueso: una linea gruesa con dos "bolas" en las puntas
    import math
    L = int(22 * scale)
    dx = math.cos(ang) * L
    dy = math.sin(ang) * L
    col = (222, 216, 198)
    pygame.draw.line(surf, col, (x - dx, y - dy), (x + dx, y + dy), max(2, int(4 * scale)))
    for s in (-1, 1):
        ex = int(x + dx * s)
        ey = int(y + dy * s)
        pygame.draw.circle(surf, col, (ex, ey), max(2, int(4 * scale)))


def _pebble(surf, x, y, r, col):
    # Piedrita: un circulito
    pygame.draw.circle(surf, col, (x, y), r)


def _manhole(surf, x, y, r):
    # Tapa de alcantarilla con radios
    pygame.draw.circle(surf, (52, 50, 58), (x, y), r)
    pygame.draw.circle(surf, (36, 34, 42), (x, y), r, 3)
    for i in range(0, 360, 45):
        import math
        a = math.radians(i)
        pygame.draw.line(surf, (36, 34, 42), (x, y), (int(x + math.cos(a) * r * 0.7), int(y + math.sin(a) * r * 0.7)), 2)


def _trash(surf, x, y, rng):
    # Bolsa de basura
    col = rng.choice([(60, 62, 72), (70, 60, 58), (58, 70, 60)])
    pygame.draw.polygon(surf, col, [(x - 14, y + 8), (x + 14, y + 8), (x + 10, y - 10), (x - 10, y - 10)])
    pygame.draw.polygon(surf, (min(255, col[0] + 20), min(255, col[1] + 20), min(255, col[2] + 20)),
                        [(x - 10, y - 10), (x, y - 4), (x + 10, y - 10)])
    pygame.draw.circle(surf, (220, 200, 90), (x + 6, y + 4), 2)


def _puddle(surf, x, y, rng):
    # Charco (elipse semitransparente)
    w = rng.randint(40, 90)
    h = rng.randint(20, 40)
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.ellipse(s, (40, 52, 70, 150), s.get_rect())
    pygame.draw.ellipse(s, (70, 96, 128, 120), s.get_rect().inflate(-8, -6))
    surf.blit(s, (x - w // 2, y - h // 2))


DECOR_CACHE = {}   # cache de decoracion por sala


# --- room_decor: genera (y cachea) la lista de adornos de una sala ---
# Usa una semilla derivada de (gx, gy) => la misma sala siempre igual.
def room_decor(room):
    key = (room.gx, room.gy)
    if key in DECOR_CACHE:
        return DECOR_CACHE[key]
    rng = random.Random((room.gx * 73856093) ^ (room.gy * 19349663))
    pr = PLAY_RECT
    items = []
    # piedritas
    for _ in range(rng.randint(5, 9)):
        x = rng.randint(pr.left + 40, pr.right - 40)
        y = rng.randint(pr.top + 40, pr.bottom - 40)
        items.append(("pebble", x, y, rng.randint(1, 3), rng.choice([ASPHALT_D, ASPHALT_L])))
    # huesos
    for _ in range(rng.randint(0, 2)):
        x = rng.randint(pr.left + 80, pr.right - 80)
        y = rng.randint(pr.top + 80, pr.bottom - 80)
        items.append(("bone", x, y, rng.uniform(0, 3.14), rng.uniform(0.8, 1.2)))
    # alcantarilla (60% de probabilidad)
    if rng.random() < 0.6:
        items.append(("manhole", rng.randint(pr.left + 90, pr.right - 90), rng.randint(pr.top + 90, pr.bottom - 90), 34))
    # basura
    for _ in range(rng.randint(0, 3)):
        items.append(("trash", rng.randint(pr.left + 60, pr.right - 60), rng.randint(pr.top + 60, pr.bottom - 60), rng))
    # charcos
    for _ in range(rng.randint(0, 3)):
        items.append(("puddle", rng.randint(pr.left + 70, pr.right - 70), rng.randint(pr.top + 70, pr.bottom - 70), rng))
    DECOR_CACHE[key] = items
    return items


# --- draw_decor: dibuja todos los adornos de la sala segun su tipo ---
def draw_decor(surf, room):
    for it in room_decor(room):
        kind = it[0]
        if kind == "pebble":
            _pebble(surf, it[1], it[2], it[3], it[4])
        elif kind == "bone":
            _bone(surf, it[1], it[2], it[3], it[4])
        elif kind == "manhole":
            _manhole(surf, it[1], it[2], it[3])
        elif kind == "trash":
            _trash(surf, it[1], it[2], it[3])
        elif kind == "puddle":
            _puddle(surf, it[1], it[2], it[3])
