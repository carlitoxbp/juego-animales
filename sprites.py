# ============================================================================
# sprites.py - SPRITES DE ANIMALES (procedurales y personalizados)
# ----------------------------------------------------------------------------
# Dos caminos:
#   1) PERSONALIZADO: si hay imagenes en assets/animales, se usan y escalan.
#   2) PROCEDURAL: si no, se dibuja el animal con figuras (circulos, etc.),
#      se le calcula un contorno y se arma el sprite final.
# get(kind, facing_right, frame, flash) es la funcion que usa el juego.
# ============================================================================

import math
import pygame
from settings import ANIMALS, DEV_MODE

try:
    import assets
    _ASSETS = True
except Exception:
    _ASSETS = False

# --- Constantes y cache ---
SCALE = 1                 # factor de escala global (agranda todos los sprites)
CANVAS = 40               # lienzo base (px) donde se dibuja cada animal
OUTLINE = (22, 18, 26)    # color del contorno
_norm_cache = {}
_cache = {}               # sprites ya renderizados (evita recalcular)


# --- _lerp: interpolacion lineal entre a y b (t=0..1) ---
def _lerp(a, b, t):
    return a + (b - a) * t


# --- _mix: mezcla dos colores RGB ---
def _mix(c1, c2, t):
    return (
        int(_lerp(c1[0], c2[0], t)),
        int(_lerp(c1[1], c2[1], t)),
        int(_lerp(c1[2], c2[2], t)),
    )


# --- lighten / darken: aclaran u oscurecen un color ---
def lighten(c, t):
    return _mix(c, (255, 255, 255), t)


def darken(c, t):
    return _mix(c, (0, 0, 0), t)


# --- Constructores de "partes": cada uno devuelve una tupla que describe una
#     figura. Se dibujan despues con _draw_part. ---
def circle(cx, cy, r, col):
    return ("circle", cx, cy, r, col)


def ellipse(cx, cy, w, h, col):
    return ("ellipse", cx, cy, w, h, col)


def rect(cx, cy, w, h, col):
    return ("rect", cx, cy, w, h, col)


def poly(pts, col):
    return ("poly", pts, col)


def line(x1, y1, x2, y2, w, col):
    return ("line", x1, y1, x2, y2, w, col)


# --- _poly_inflate: agranda un poligono hacia afuera (para el contorno) ---
def _poly_inflate(pts, amount):
    if amount == 0:
        return pts
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    out = []
    for x, y in pts:
        dx = x - cx
        dy = y - cy
        d = math.hypot(dx, dy) or 1
        out.append((x + dx / d * amount, y + dy / d * amount))
    return out


# --- _draw_part: dibuja UNA parte (tupla) en el surface ---
def _draw_part(surf, part, inflate, color):
    kind = part[0]
    if kind == "circle":
        x, y, r = part[1], part[2], part[3]
        pygame.draw.circle(surf, color, (int(x), int(y)), int(r + inflate))
    elif kind == "ellipse":
        x, y, w, h = part[1], part[2], part[3], part[4]
        r = pygame.Rect(0, 0, int(w + inflate * 2), int(h + inflate * 2))
        r.center = (int(x), int(y))
        pygame.draw.ellipse(surf, color, r)
    elif kind == "rect":
        x, y, w, h = part[1], part[2], part[3], part[4]
        r = pygame.Rect(0, 0, int(w + inflate * 2), int(h + inflate * 2))
        r.center = (int(x), int(y))
        pygame.draw.rect(surf, color, r)
    elif kind == "line":
        x1, y1, x2, y2, w = part[1], part[2], part[3], part[4], part[5]
        pygame.draw.line(surf, color, (int(x1), int(y1)), (int(x2), int(y2)), int(w + inflate * 2))
    elif kind == "poly":
        pts = part[1]
        pts = _poly_inflate(pts, inflate)
        pygame.draw.polygon(surf, color, [(int(x), int(y)) for x, y in pts])


# --- _render: dibuja una lista de partes en un lienzo nuevo ---
def _render(parts, inflate, color=None):
    img = pygame.Surface((CANVAS, CANVAS), pygame.SRCALPHA)
    for p in parts:
        c = color if color is not None else p[-1]
        _draw_part(img, p, inflate, c)
    return img


# --- _legs: dibuja las 4 patas (frame cambia levemente el paso) ---
def _legs(x0, y0, colors, frame):
    dark, base = colors
    swing = 2 if frame else -2
    parts = []
    parts.append(rect(x0 - 5, y0 + 3 + (1 if frame else 0), 4, 9, dark))
    parts.append(rect(x0 - 1, y0 + 3 + (0 if frame else 1), 4, 9, base))
    parts.append(rect(x0 + 8, y0 + 3 + (0 if frame else 1), 4, 9, base))
    parts.append(rect(x0 + 12, y0 + 3 + (1 if frame else 0), 4, 9, dark))
    return parts


# --- _quad: cuerpo cuadrupedo generico (perro/gato/rata/cerdo).
#     "opts" controla cola, orejas, hocico, collar, blaze. ---
def _quad(body, accent, opts, frame):
    light = lighten(body, 0.4)
    dark = darken(body, 0.32)
    deep = darken(body, 0.5)
    parts = []
    parts += _legs(15, 20, (darken(body, 0.4), body), frame)
    tail = opts.get("tail")
    if tail == "bushy":
        parts.append(ellipse(7, 15, 6, 9, dark))
        parts.append(ellipse(6, 17, 4, 5, deep))
    elif tail == "thin":
        parts.append(line(9, 16, 3, 10, 3, dark))
    elif tail == "curly":
        parts.append(line(9, 16, 4, 12, 3, dark))
        parts.append(circle(4, 11, 3, dark))
    body_c = circle(19, 18, 10, body)
    parts.append(body_c)
    parts.append(ellipse(19, 22, 16, 8, light))
    parts.append(ellipse(18, 14, 14, 6, lighten(body, 0.2)))
    head = opts.get("head", (28, 14, 7))
    hx, hy, hr = head
    parts.append(circle(hx, hy, hr, body))
    parts.append(ellipse(hx, hy - hr * 0.4, hr * 1.4, hr, lighten(body, 0.2)))
    ear = opts.get("ear", "floppy")
    if ear == "floppy":
        parts.append(ellipse(hx - 3, hy - 2, 6, 11, dark))
        parts.append(ellipse(hx + 3, hy - 3, 5, 9, dark))
    elif ear == "pointy":
        parts.append(poly([(hx - 4, hy - 3), (hx - 6, hy - 12), (hx + 0, hy - 5)], dark))
        parts.append(poly([(hx + 3, hy - 4), (hx + 4, hy - 13), (hx + 7, hy - 5)], dark))
    elif ear == "round":
        parts.append(circle(hx - 3, hy - 4, 4, dark))
        parts.append(circle(hx + 3, hy - 5, 4, dark))
    elif ear == "pig":
        parts.append(poly([(hx - 2, hy - 4), (hx - 7, hy - 9), (hx + 0, hy - 6)], dark))
    snout = opts.get("snout")
    if snout:
        parts.append(ellipse(hx + hr * 0.9, hy + 2, hr, hr * 0.8, lighten(body, 0.1)))
        parts.append(circle(hx + hr * 1.35, hy + 2, 1.6, deep))
        parts.append(circle(hx + hr * 1.6, hy + 1, 1.2, deep))
    if opts.get("collar"):
        parts.append(rect(hx - hr - 1, hy + 4, 4, 9, accent))
        parts.append(circle(hx - hr - 1, hy + 9, 2, lighten(accent, 0.4)))
    if opts.get("blaze"):
        parts.append(ellipse(hx, hy - 1, hr * 0.5, hr * 1.4, lighten(body, 0.55)))
    eye = (hx + 2, hy - 2)
    parts.append(circle(eye[0], eye[1], 2.4, (245, 245, 248)))
    parts.append(circle(eye[0] + 0.6, eye[1], 1.2, (26, 22, 30)))
    return parts


# --- _bird: cuerpo de ave (paloma / gallina) ---
def _bird(body, accent, opts, frame):
    light = lighten(body, 0.4)
    dark = darken(body, 0.32)
    wingspan = 15 if frame else 11
    parts = []
    for s in (-1, 1):
        parts.append(ellipse(18 - 5 * s, 24, 4, 8, dark))
    if opts.get("hen"):
        parts.append(ellipse(10, 18, 14, 10, dark))
        parts.append(ellipse(9, 16, 10, 7, light))
    wing = ellipse(18, 16, wingspan, 9, dark)
    parts.append(wing)
    parts.append(ellipse(18, 17, 18, 12, body))
    parts.append(ellipse(18, 20, 13, 7, light))
    parts.append(circle(27, 11, 6, body))
    parts.append(circle(27, 10, 5, light))
    parts.append(poly([(31, 11), (37, 12), (31, 14)], (246, 190, 74)))
    if opts.get("comb"):
        parts.append(poly([(25, 6), (27, 1), (28, 6), (30, 2), (31, 7)], accent))
        parts.append(poly([(26, 15), (28, 19), (29, 15)], accent))
    if opts.get("tailfeathers"):
        parts.append(ellipse(6, 12, 8, 12, dark))
        parts.append(ellipse(5, 13, 6, 9, lighten(body, 0.1)))
    parts.append(circle(28, 10, 2.2, (245, 245, 248)))
    parts.append(circle(28.5, 10, 1.1, (26, 22, 30)))
    return parts


# --- _fish: cuerpo de pez ---
def _fish(body, accent, opts, frame):
    light = lighten(body, 0.4)
    dark = darken(body, 0.32)
    parts = []
    finup = 1 if frame else 0
    parts.append(poly([(6, 20), (0, 14), (0, 26)], dark))
    parts.append(ellipse(19, 20, 24, 13, body))
    parts.append(ellipse(19, 22, 20, 8, light))
    parts.append(ellipse(19, 16, 18, 6, lighten(body, 0.25)))
    parts.append(poly([(18, 14), (24, 8 + finup), (26, 15)], dark))
    parts.append(ellipse(9, 20, 8, 7, accent))
    parts.append(circle(27, 18, 2.4, (245, 245, 248)))
    parts.append(circle(27.6, 18, 1.2, (26, 22, 30)))
    parts.append(circle(12, 22, 1.2, dark))
    parts.append(circle(16, 24, 1.0, dark))
    return parts


# --- _human: personaje humano procedural (hombre/mujer). Es un placeholder
#     hasta que haya sprites personalizados en assets/animales/<kind>/. ---
def _human(body, accent, opts, frame):
    skin = body
    shirt = accent
    pants = darken(accent, 0.48)
    hair = darken(body, 0.62)
    swing = 1 if frame else -1
    parts = []
    # Piernas y zapatos (el frame alterna el paso)
    parts.append(rect(16, 30 + swing, 5, 9, pants))
    parts.append(rect(24, 30 - swing, 5, 9, pants))
    parts.append(rect(16, 34 + swing, 6, 4, darken(pants, 0.45)))
    parts.append(rect(24, 34 - swing, 6, 4, darken(pants, 0.45)))
    # Pelo largo por detras (mujer)
    if opts.get("long_hair"):
        parts.append(ellipse(20, 13, 16, 20, hair))
    # Torso
    tw = 12 if opts.get("slim") else 14
    parts.append(rect(20, 22, tw, 13, shirt))
    parts.append(ellipse(20, 26, tw - 2, 8, lighten(shirt, 0.16)))
    # Brazos y manos
    parts.append(rect(12.5, 21 + swing, 4.5, 12, shirt))
    parts.append(rect(27.5, 21 - swing, 4.5, 12, shirt))
    parts.append(circle(12.5, 27 + swing, 2.4, skin))
    parts.append(circle(27.5, 27 - swing, 2.4, skin))
    # Cuello y cabeza
    parts.append(rect(20, 16.5, 5, 6, skin))
    parts.append(circle(20, 10, 6, skin))
    # Pelo
    parts.append(ellipse(20, 5.5, 13, 8, hair))
    if opts.get("long_hair"):
        parts.append(ellipse(14, 12, 4, 12, hair))
        parts.append(ellipse(26, 12, 4, 12, hair))
    # Cara: ojos y boca
    parts.append(circle(17.8, 10, 1.2, (34, 30, 38)))
    parts.append(circle(22.2, 10, 1.2, (34, 30, 38)))
    parts.append(line(19, 13, 21, 13, 1, darken(skin, 0.45)))
    return parts


# --- _build_parts: elige el cuerpo segun "shape" y arma la lista de partes ---
def _build_parts(shape, body, accent, frame):
    if shape == "human_m":
        return _human(body, accent, dict(), frame)
    if shape == "human_f":
        return _human(body, accent, dict(long_hair=True, slim=True), frame)
    if shape == "dog":
        opts = dict(tail="bushy", ear="floppy", snout=True, collar=True,
                    head=(28, 14, 7), blaze=None)
        return _quad(body, accent, opts, frame)
    if shape == "cat":
        opts = dict(tail="thin", ear="pointy", snout=True, head=(28, 14, 6))
        return _quad(body, accent, opts, frame)
    if shape == "rat":
        opts = dict(tail="thin", ear="round", snout=True, head=(28, 14, 5))
        parts = _quad(body, accent, opts, frame)
        return parts
    if shape == "pig":
        opts = dict(tail="curly", ear="pig", snout=True, head=(28, 15, 7))
        parts = _quad(body, accent, opts, frame)
        return parts
    if shape == "hen":
        return _bird(body, accent, dict(hen=True, comb=True, tailfeathers=True), frame)
    if shape == "bird":
        return _bird(body, accent, dict(), frame)
    if shape == "fish":
        return _fish(body, accent, dict(), frame)
    return _quad(body, accent, dict(tail="bushy", ear="floppy", snout=True), frame)


# --- _whiten: copia blanca del sprite con cierta transparencia (destello) ---
def _whiten(img, alpha):
    w = img.copy()
    w.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGBA_MAX)
    w.set_alpha(alpha)
    return w


# --- _redden: copia roja del sprite (mantiene la forma, tinta de daño) ---
def _redden(img, alpha):
    w = img.copy()
    w.fill((255, 40, 40, 255), special_flags=pygame.BLEND_RGBA_MULT)
    w.set_alpha(alpha)
    return w


# --- _apply_flash: parpadeo de daño sobre un sprite ya escalado.
#     flash: 0 = sin efecto, 1 = BLANCO, 2 = ROJO. ---
def _apply_flash(img, flash):
    if flash == 1:
        tint = _whiten(img, 210)
    elif flash == 2:
        tint = _redden(img, 195)
    else:
        return img
    out = img.copy()
    out.blit(tint, (0, 0))
    return out


# --- _custom: sprite PERSONALIZADO (desde assets/animales). None si no hay.
#     Busca frames por ESTADO especial (assets/animales/<kind>/<estado>/) y por
#     DIRECCION (assets/animales/<kind>/<direccion>/), si no usa la animacion
#     base. Recorta el frame, lo escala a la altura del animal y lo voltea si
#     hace falta. ---
def _custom(kind, facing_right, frame, flash, direction=None, state=None):
    frames = None
    # 1) ESTADO especial (daño / dañorecibido / muerte): tiene prioridad
    if state:
        frames = assets.custom_animal_frames_dir(kind, state)
        if frames:
            # los frames de estado se dibujan mirando a la DERECHA y se voltean
            # solos cuando el personaje mira hacia la izquierda
            facing_right = (direction != "izquierda")
    # 2) frames de la DIRECCION de movimiento
    if not frames and direction:
        frames = assets.custom_animal_frames_dir(kind, direction)
        if frames:
            facing_right = True          # el dibujo ya mira en esa direccion
        elif direction in ("izquierda", "derecha"):
            # respaldo: usar el lado opuesto y voltearlo
            other = "derecha" if direction == "izquierda" else "izquierda"
            side = assets.custom_animal_frames_dir(kind, other)
            if side:
                frames = side
                facing_right = (direction == "derecha")
    # 4) respaldo final: animacion base (solo si el animal NO usa carpetas)
    if not frames and not assets.has_direction_folders(kind) and not assets.has_state_folders(kind):
        frames = assets.custom_animal_frames(kind)
    if not frames:
        return None
    frame = frame % len(frames)
    key = (kind, "C", facing_right, frame, flash, direction, state)
    if key in _cache:
        return _cache[key]
    src = frames[frame]
    br = src.get_bounding_rect()
    if br.width > 0 and br.height > 0:
        src = src.subsurface(br).copy()
    radius = ANIMALS[kind]["radius"]
    target_h = max(16, int(radius * 2.95))
    w, h = src.get_size()
    scale = target_h / h
    size = (max(1, int(w * scale)), target_h)
    img = pygame.transform.scale(src, size)
    img = _apply_flash(img, flash)
    if not facing_right:
        img = pygame.transform.flip(img, True, False)
    _cache[key] = img
    return img


# --- get: devuelve el sprite listo para dibujar.
#     Si hay sprite personalizado lo usa; si no, genera el procedural.
#     frame: indice de animacion (se cicla). flash: 0..1 (destello blanco). ---
def get(kind, facing_right=True, frame=0, flash=0, direction=None, state=None):
    if _ASSETS:
        custom = _custom(kind, facing_right, frame, flash, direction, state)
        if custom is not None:
            return custom
    frame = frame % 2
    key = (kind, facing_right, frame, flash)
    if key in _cache:
        return _cache[key]
    data = ANIMALS[kind]
    body = data["body"]
    accent = data["accent"]
    parts = _build_parts(data["shape"], body, accent, frame)
    small = pygame.Surface((CANVAS, CANVAS), pygame.SRCALPHA)
    for dx in (-2, -1, 0, 1, 2):
        for dy in (-2, -1, 0, 1, 2):
            if dx == 0 and dy == 0:
                continue
            sil = _render(parts, inflate=2, color=OUTLINE)
            small.blit(sil, (dx, dy))
    small.blit(_render(parts, 0), (0, 0))
    if flash:
        col = (255, 255, 255) if flash == 1 else (255, 70, 70)
        overlay = _render(parts, 0, color=col)
        overlay.set_alpha(210 if flash == 1 else 195)
        small.blit(overlay, (0, 0))
    big = pygame.transform.scale(small, (CANVAS * SCALE, CANVAS * SCALE))
    if not facing_right:
        big = pygame.transform.flip(big, True, False)
    _cache[key] = big
    return big


# --- get_icon: imagen fija para menus/HUD (carpeta "icono", o el sprite base) ---
def get_icon(kind):
    if _ASSETS:
        ic = assets.custom_animal_icon(kind)
        if ic is not None:
            return ic
    return get(kind, True, 0, 0, direction="abajo")


# --- foot_anchor: punto de apoyo (pies) dentro del sprite procedural ---
def foot_anchor():
    return (CANVAS * SCALE) / 2, (CANVAS * SCALE) * 0.83
