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

# --- Tileset (assets/mapas/TILESET.* o roguelikeCity*) ---
# Modo A: hoja TILESET 1024x1024 (grilla de referencia 20x20, se quita al recortar).
# Modo B: hoja roguelikeCity (Kenney, tiles 16x16 con separacion de 1px).
TS_GRID = 20
TS_FLOOR_RECT = (25, 25, 492, 337)      # bloque de texturas (vereda, asfalto, ladrillo)
TS_WALL_RECT = (255, 392, 230, 118)     # panel de ladrillo para los muros
TS_BG = (30, 30, 29)                    # color de fondo de la hoja (se vuelve transparente)
TS_KEY_TOL = 26                         # tolerancia para recortar el fondo de los props
# nombre -> (rect en la hoja, escala, peso, margen extra al ubicarlo)
TS_PROPS = {
    "fence":        ((537, 273, 176, 75), 0.55, 1.0, 18),
    "fence_broken": ((729, 273, 120, 74), 0.55, 0.8, 16),
    "trashbags":    ((882, 278, 120, 70), 0.50, 1.4, 14),
    "garbage":      ((835, 383, 70, 63), 0.55, 1.3, 14),
    "barrel":       ((828, 494, 36, 61), 0.70, 0.9, 12),
    "panel":        ((892, 690, 112, 105), 0.50, 0.8, 16),
    "panel2":       ((870, 869, 140, 139), 0.45, 0.6, 18),
    "cage":         ((420, 681, 82, 83), 0.55, 0.8, 16),
    "woodcage":     ((419, 781, 80, 83), 0.58, 0.6, 16),
    "crate":        ((530, 783, 75, 76), 0.62, 0.0, 14),
    "carton":       ((624, 702, 75, 62), 0.58, 0.0, 14),
    "dumpster":     ((927, 372, 72, 75), 0.60, 0.0, 16),
    "bowl_blue":    ((416, 885, 41, 29), 0.60, 0.9, 10),
    "bowl_orange":  ((466, 889, 38, 25), 0.60, 0.7, 10),
    "tire":         ((416, 932, 86, 43), 0.55, 1.0, 12),
    "bottle":       ((828, 565, 28, 43), 0.60, 0.8, 8),
}
# Props que NO se usan como decoracion: son sprites de obstaculos rompibles
TS_OBSTACLE_PROPS = ("crate", "carton", "dumpster")

# --- Config roguelikeCity (Kenney, 16x16, stride 17px) ---
RC_STRIDE = 17
RC_TILE = 16
# (col, row) de tiles a usar
RC_FLOOR_TILES = [(8, 1), (9, 1), (10, 1), (11, 1), (8, 2), (9, 2), (10, 2), (11, 2)]  # concreto gris
RC_WALL_TILE = (1, 1)      # ladrillo marron
RC_PROP_TILES = {
    # nombre: ((col,row), escala, peso, margen) - props con alfa
    "crate":      ((0, 18), 2.2, 0.0, 12),
    "carton":     ((1, 18), 2.2, 0.0, 12),
    "dumpster":   ((2, 18), 2.4, 0.0, 14),
    "cone":       ((3, 18), 2.0, 1.0, 10),
    "barrel":     ((4, 18), 2.0, 0.9, 10),
    "tree":       ((0, 15), 2.4, 0.9, 18),
    "bush":       ((1, 15), 2.0, 1.2, 12),
    "bench":      ((2, 15), 2.2, 0.7, 14),
    "sign":       ((3, 15), 2.0, 0.8, 10),
}
_ts_floor = None
_ts_walls = None
_ts_props = {}
_ts_shadows = {}


# --- _fit: escala una imagen a "size" (suaviza si hay que reducir mucho) ---
def _fit(img, size):
    if img.get_width() <= size[0] and img.get_height() <= size[1]:
        return pygame.transform.scale(img, size)
    return pygame.transform.smoothscale(img, size)


# --- _sheet: hoja de tiles activa (o None si no hay) ---
def _sheet():
    if not _ASSETS:
        return None
    return assets.tileset_image()


def _mode():
    img = _sheet()
    if img is None:
        return None
    # Hoja TILESET calibrada (1024x1024, grilla 20x20)
    if img.get_width() >= 900 and img.get_height() >= 900:
        return "tileset"
    # Kenney roguelikeCity (16x16, stride 17)
    if img.get_width() >= 600 and img.get_height() >= 400:
        return "roguelike"
    return None


# --- _clean_crop: recorta la hoja y quita la grilla de referencia (20x20)
#     interpolando las lineas claras con los pixeles vecinos ---
def _clean_crop(rect):
    sheet = _sheet()
    if sheet is None or _mode() != "tileset":
        return None
    rect = pygame.Rect(rect).clip(sheet.get_rect())
    out = sheet.subsurface(rect).copy()
    fw, fh = sheet.get_size()
    w, h = out.get_size()
    for i in range(1, TS_GRID):
        gx = int(i * fw / TS_GRID)
        lx0, lx1 = gx - 1 - rect.x, gx + 1 - rect.x
        if lx1 < 0 or lx0 >= w:
            continue
        c0 = max(0, min(w - 1, gx - 3 - rect.x))
        c1 = max(0, min(w - 1, gx + 3 - rect.x))
        for y in range(h):
            a = out.get_at((c0, y))
            b = out.get_at((c1, y))
            for lx in range(max(0, lx0), min(w - 1, lx1) + 1):
                t = (lx - c0) / (c1 - c0) if c1 != c0 else 0
                out.set_at((lx, y), (
                    int(a.r + (b.r - a.r) * t),
                    int(a.g + (b.g - a.g) * t),
                    int(a.b + (b.b - a.b) * t),
                ))
    for i in range(1, TS_GRID):
        gy = int(i * fh / TS_GRID)
        ly0, ly1 = gy - 1 - rect.y, gy + 1 - rect.y
        if ly1 < 0 or ly0 >= h:
            continue
        r0 = max(0, min(h - 1, gy - 3 - rect.y))
        r1 = max(0, min(h - 1, gy + 3 - rect.y))
        for x in range(w):
            a = out.get_at((x, r0))
            b = out.get_at((x, r1))
            for ly in range(max(0, ly0), min(h - 1, ly1) + 1):
                t = (ly - r0) / (r1 - r0) if r1 != r0 else 0
                out.set_at((x, ly), (
                    int(a.r + (b.r - a.r) * t),
                    int(a.g + (b.g - a.g) * t),
                    int(a.b + (b.b - a.b) * t),
                ))
    return out


def _rc_tile(col, row):
    sheet = _sheet()
    if sheet is None:
        return None
    x = col * RC_STRIDE
    y = row * RC_STRIDE
    if x + RC_TILE > sheet.get_width() or y + RC_TILE > sheet.get_height():
        return None
    return sheet.subsurface(pygame.Rect(x, y, RC_TILE, RC_TILE)).copy()


# --- _key_quit_fondo: copia un recorte con alfa, volviendo transparente el
#     fondo liso de la hoja (inundando desde los bordes para no agujerear el
#     interior de los props) y suavizando el borde ---
def _key_quit_fondo(crop):
    w, h = crop.get_size()
    out = pygame.Surface((w, h), pygame.SRCALPHA)
    out.blit(crop, (0, 0))
    br, bg, bb = TS_BG
    tol = TS_KEY_TOL
    cols = []
    for y in range(h):
        for x in range(w):
            c = crop.get_at((x, y))
            cols.append((c[0], c[1], c[2]))

    def dist(i):
        r, g, b = cols[i]
        return abs(r - br) + abs(g - bg) + abs(b - bb)

    n = w * h
    removed = bytearray(n)
    stack = []
    for x in range(w):
        for y in (0, h - 1):
            i = y * w + x
            if not removed[i] and dist(i) <= tol:
                removed[i] = 1
                stack.append(i)
    for y in range(h):
        for x in (0, w - 1):
            i = y * w + x
            if not removed[i] and dist(i) <= tol:
                removed[i] = 1
                stack.append(i)
    while stack:
        i = stack.pop()
        x = i % w
        y = i // w
        for j in ((i - 1) if x > 0 else -1, (i + 1) if x < w - 1 else -1,
                  (i - w) if y > 0 else -1, (i + w) if y < h - 1 else -1):
            if j >= 0 and not removed[j] and dist(j) <= tol:
                removed[j] = 1
                stack.append(j)
    for i in range(n):
        x = i % w
        y = i // w
        if removed[i]:
            out.set_at((x, y), (0, 0, 0, 0))
            continue
        edge = ((x > 0 and removed[i - 1]) or (x < w - 1 and removed[i + 1]) or
                (y > 0 and removed[i - w]) or (y < h - 1 and removed[i + w]))
        if edge:
            a = (dist(i) - tol) * 255 // (tol * 2)
            if a < 255:
                r, g, b = cols[i]
                out.set_at((x, y), (r, g, b, max(0, min(255, a))))
    return out


# --- _prop: imagen (escalada y con alfa) de una decoracion del tileset ---
def _prop(name, flip=False):
    key = (name, flip, _mode())
    if key in _ts_props:
        return _ts_props[key]
    sheet = _sheet()
    if sheet is None:
        _ts_props[key] = None
        return None
    mode = _mode()
    if mode == "tileset":
        if name not in TS_PROPS:
            _ts_props[key] = None
            return None
        (rx, ry, rw, rh), scale = TS_PROPS[name][0], TS_PROPS[name][1]
        crop = _clean_crop((rx, ry, rw, rh))
        if crop is None:
            _ts_props[key] = None
            return None
        img = _key_quit_fondo(crop)
        nw = max(1, int(round(img.get_width() * scale)))
        nh = max(1, int(round(img.get_height() * scale)))
        img = pygame.transform.smoothscale(img, (nw, nh))
    elif mode == "roguelike":
        if name not in RC_PROP_TILES:
            _ts_props[key] = None
            return None
        (col, row), scale, _w, _m = RC_PROP_TILES[name]
        tile = _rc_tile(col, row)
        if tile is None:
            _ts_props[key] = None
            return None
        # los tiles roguelike ya traen alfa
        img = tile.copy()
        nw = max(1, int(round(img.get_width() * scale)))
        nh = max(1, int(round(img.get_height() * scale)))
        img = pygame.transform.scale(img, (nw, nh))
    else:
        _ts_props[key] = None
        return None
    if flip:
        img = pygame.transform.flip(img, True, False)
    _ts_props[key] = img
    return img


# --- _prop_shadow: sombra ovalada cacheada para sentar los props en el piso ---
def _prop_shadow(w, h):
    key = (w, h)
    sh = _ts_shadows.get(key)
    if sh is None:
        sw = max(8, int(w * 0.85))
        shh = max(6, int(h * 0.18))
        sh = pygame.Surface((sw, shh), pygame.SRCALPHA)
        pygame.draw.ellipse(sh, (8, 8, 12, 80), sh.get_rect())
        _ts_shadows[key] = sh
    return sh


# --- Props usados por los obstaculos destructibles (clave de OBSTACLES) ---
# clave -> (nombre del prop del tileset, multiplicador de escala, tinte RGB o None)
OBSTACLE_PROPS = {
    "caja":     ("crate", 1.0, None),
    "carton":   ("carton", 1.0, None),
    "basurero": ("dumpster", 1.0, None),
}


# --- obstacle_prop: sprite (con alfa) de un obstaculo destructible ---
# Devuelve None si no hay tileset (el obstaculo cae al dibujo procedural).
def obstacle_prop(kind):
    info = OBSTACLE_PROPS.get(kind)
    if info is None or _sheet() is None:
        return None
    key = ("obst", kind, _mode())
    if key in _ts_props:
        return _ts_props[key]
    name, mult, tint = info
    img = _prop(name)
    if img is None:
        _ts_props[key] = None
        return None
    if abs(mult - 1.0) > 1e-3:
        img = pygame.transform.smoothscale(
            img, (max(1, int(round(img.get_width() * mult))),
                  max(1, int(round(img.get_height() * mult)))))
    if tint is not None:
        img = img.copy()
        img.fill((tint[0], tint[1], tint[2], 255), special_flags=pygame.BLEND_RGBA_MULT)
    _ts_props[key] = img
    return img


def prop_shadow(w, h):
    return _prop_shadow(w, h)


# --- _floor_tileset: arma el piso con el bloque de texturas de la hoja ---
def _floor_tileset(pr):
    global _ts_floor
    if _ts_floor is not None:
        return _ts_floor
    mode = _mode()
    if mode == "tileset":
        crop = _clean_crop(TS_FLOOR_RECT)
        if crop is None:
            return None
        tex = _fit(crop, (pr.width, pr.height))
        _ts_floor = tex
        return tex
    if mode == "roguelike":
        tiles = []
        for c, r in RC_FLOOR_TILES:
            t = _rc_tile(c, r)
            if t is not None:
                tiles.append(pygame.transform.scale(t, (32, 32)))
        if not tiles:
            return None
        tex = pygame.Surface((pr.width, pr.height))
        i = 0
        cols = 4
        for y in range(0, pr.height, 32):
            for x in range(0, pr.width, 32):
                tex.blit(tiles[i % len(tiles)], (x, y))
                i += 1
            i += cols  # leve variacion por fila
        _ts_floor = tex
        return tex
    return None


# --- _walls_tileset: capa con los 4 muros de ladrillo + sombra interior ---
def _walls_tileset():
    global _ts_walls
    if _ts_walls is not None:
        return _ts_walls
    mode = _mode()
    if mode == "tileset":
        crop = _clean_crop(TS_WALL_RECT)
        if crop is None:
            return None
        rw, rh = crop.get_size()
        th = WALL_T
        tw = max(1, int(round(rw * th / rh)))
        tile = pygame.transform.smoothscale(crop, (tw, th))
    elif mode == "roguelike":
        t = _rc_tile(*RC_WALL_TILE)
        if t is None:
            return None
        tile = pygame.transform.scale(t, (WALL_T, WALL_T))
    else:
        return None
    layer = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    strips = (
        pygame.Rect(0, 0, WIDTH, WALL_T),
        pygame.Rect(0, HEIGHT - WALL_T, WIDTH, WALL_T),
        pygame.Rect(0, WALL_T, WALL_T, HEIGHT - 2 * WALL_T),
        pygame.Rect(WIDTH - WALL_T, WALL_T, WALL_T, HEIGHT - 2 * WALL_T),
    )
    for r in strips:
        layer.set_clip(r)
        _tile_fill(layer, tile, r)
    layer.set_clip(None)
    shade = (10, 9, 14, 170)
    pygame.draw.rect(layer, shade, pygame.Rect(0, WALL_T - 6, WIDTH, 6))
    pygame.draw.rect(layer, shade, pygame.Rect(0, HEIGHT - WALL_T, WIDTH, 6))
    pygame.draw.rect(layer, shade, pygame.Rect(WALL_T - 6, WALL_T, 6, HEIGHT - 2 * WALL_T))
    pygame.draw.rect(layer, shade, pygame.Rect(WIDTH - WALL_T, WALL_T, 6, HEIGHT - 2 * WALL_T))
    pygame.draw.rect(layer, (22, 20, 28), pygame.Rect(0, 0, WIDTH, HEIGHT), width=2)
    _ts_walls = layer
    return layer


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
        if _sheet() is not None:
            _floor_tex = _floor_tileset(pr)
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
    # --- Version con tileset de ladrillo ---
    if _ASSETS and _sheet() is not None:
        surf.blit(_walls_tileset(), (0, 0))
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


DECOR_CACHE = {}   # cache de decoracion por sala


# --- _ts_room_decor: adornos de una sala usando los props del tileset ---
# Elige entre 4 y 7 props al azar (con pesos), evitando el centro (spawn),
# las puertas, los NPCs y los obstaculos ya ubicados en la sala.
def _ts_room_decor(room, rng, pr):
    mode = _mode()
    if mode == "tileset":
        source = TS_PROPS
    elif mode == "roguelike":
        source = RC_PROP_TILES
    else:
        return []
    pool = [n for n in source if n not in TS_OBSTACLE_PROPS]
    pads = [pygame.Rect(WIDTH // 2 - 100, HEIGHT // 2 - 100, 200, 200)]
    for side in getattr(room, "neighbors", {}):
        if side == "norte":
            pads.append(pygame.Rect(WIDTH // 2 - 110, pr.top, 220, 80))
        elif side == "sur":
            pads.append(pygame.Rect(WIDTH // 2 - 110, pr.bottom - 80, 220, 80))
        elif side == "oeste":
            pads.append(pygame.Rect(pr.left, HEIGHT // 2 - 110, 80, 220))
        elif side == "este":
            pads.append(pygame.Rect(pr.right - 80, HEIGHT // 2 - 110, 80, 220))
    for n in getattr(room, "npcs", []):
        pads.append(pygame.Rect(n.x - 70, n.y - 70, 140, 140))
    for o in getattr(room, "obstacles", []):
        pads.append(pygame.Rect(o.x - 55, o.y - 55, 110, 110))
    items = []
    rects = []
    target = rng.randint(5, 8)
    for _ in range(target * 4):
        if len(items) >= target or not pool:
            break
        weights = [source[n][2] for n in pool]
        name = rng.choices(pool, weights)[0]
        img = _prop(name)
        if img is None:
            pool.remove(name)
            continue
        w, h = img.get_size()
        margin = source[name][3]
        x = rng.randint(pr.left + w // 2 + 8, max(pr.left + w // 2 + 8, pr.right - w // 2 - 8))
        y = rng.randint(pr.top + h + 8, max(pr.top + h + 8, pr.bottom - 8))
        rect = pygame.Rect(0, 0, w + margin * 2, h + margin)
        rect.midbottom = (x, y + margin)
        if any(rect.colliderect(p) for p in pads):
            continue
        if any(rect.colliderect(other) for other in rects):
            continue
        rects.append(rect)
        items.append(("prop", name, x, y, rng.random() < 0.5))
        pool.remove(name)
    return items


# --- _draw_prop: dibuja un prop del tileset con su sombra en la base ---
def _draw_prop(surf, name, x, y, flip):
    img = _prop(name, flip)
    if img is None:
        return
    w, h = img.get_size()
    sh = _prop_shadow(w, h)
    surf.blit(sh, (x - sh.get_width() // 2, y - sh.get_height() // 2))
    surf.blit(img, (x - w // 2, y - h))


# --- room_decor: genera (y cachea) la lista de adornos de una sala ---
# Usa una semilla derivada de (gx, gy) => la misma sala siempre igual.
def room_decor(room):
    key = (room.gx, room.gy)
    if key in DECOR_CACHE:
        return DECOR_CACHE[key]
    rng = random.Random((room.gx * 73856093) ^ (room.gy * 19349663))
    pr = PLAY_RECT
    if _ASSETS and _sheet() is not None:
        items = _ts_room_decor(room, rng, pr)
        DECOR_CACHE[key] = items
        return items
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
    DECOR_CACHE[key] = items
    return items


# --- draw_decor: dibuja todos los adornos de la sala segun su tipo ---
def draw_decor(surf, room):
    for it in room_decor(room):
        kind = it[0]
        if kind == "prop":
            _draw_prop(surf, it[1], it[2], it[3], it[4])
        elif kind == "pebble":
            _pebble(surf, it[1], it[2], it[3], it[4])
        elif kind == "bone":
            _bone(surf, it[1], it[2], it[3], it[4])
        elif kind == "manhole":
            _manhole(surf, it[1], it[2], it[3])
        elif kind == "trash":
            _trash(surf, it[1], it[2], it[3])
