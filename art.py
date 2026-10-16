# ============================================================================
# art.py - DIBUJO PROCEDURAL DE ANIMALES (a mano con figuras)
# ----------------------------------------------------------------------------
# Cuando NO hay un sprite personalizado, el juego dibuja cada animal con
# circulos, elipses y poligonos usando estos helpers. Tambien dibuja las
# barras de vida.
#
# Idea clave: se calculan dos ejes a partir del angulo "facing":
#   (fx, fy) = direccion a la que mira el animal
#   (px, py) = perpendicular (para abrir orejas, ojos, cola a los costados)
# ============================================================================

import math
import pygame
from settings import WHITE, GOLD


# --- Mezclado de colores (utilidades internas) ---
def _lerp(a, b, t):
    # Interpolacion lineal entre a y b segun t (0..1)
    return a + (b - a) * t


def _mix(c1, c2, t):
    # Mezcla dos colores RGB y devuelve una tupla de enteros
    return (
        int(_lerp(c1[0], c2[0], t)),
        int(_lerp(c1[1], c2[1], t)),
        int(_lerp(c1[2], c2[2], t)),
    )


def _lighten(c, t):
    # Aclara un color mezclandolo con blanco
    return _mix(c, (255, 255, 255), t)


def _darken(c, t):
    # Oscurece un color mezclandolo con negro
    return _mix(c, (0, 0, 0), t)


# ============================================================================
# draw_creature: dibuja un animal entero en "surf".
#   cx, cy    -> centro donde se dibuja
#   r         -> radio (tamano)
#   shape     -> tipo ("dog", "cat", "bird", "fish", "hen", "pig", "rat")
#   body/accent -> colores base y de acento
#   facing    -> angulo en radianes hacia donde mira
#   hurt/flash-> 0..1, tinen el cuerpo de rojo (dano) o blanco (destello)
# ============================================================================
def draw_creature(surf, cx, cy, r, shape, body, accent, facing, hurt=0.0, flash=0.0):
    # --- Efectos de color: destello blanco (flash) y tinte rojo (hurt) ---
    if flash > 0:
        body = _mix(body, WHITE, min(1.0, flash))
        accent = _mix(accent, WHITE, min(1.0, flash))
    if hurt > 0:
        body = _mix(body, (230, 90, 90), min(1.0, hurt * 2.2))

    # --- Ejes de orientacion: forward (fx,fy) y perpendicular (px,py) ---
    fx = math.cos(facing)
    fy = math.sin(facing)
    px = -fy
    py = fx
    cx = int(cx)
    cy = int(cy)
    r = int(max(6, r))

    # --- Colores derivados ---
    dark = _darken(body, 0.28)
    outline = _darken(body, 0.5)

    # --- PEZ ---
    if shape == "fish":
        body_rect = pygame.Rect(cx - r * 1.4, cy - r * 0.8, int(r * 2.4), int(r * 1.6))
        pygame.draw.ellipse(surf, body, body_rect)
        # cola triangular detras
        tail = [
            (cx - fx * r * 1.3, cy - fy * r * 1.3),
            (cx - fx * r * 1.3 + px * r * 0.9 + fx * r * 0.6, cy - fy * r * 1.3 + py * r * 0.9 + fy * r * 0.6),
            (cx - fx * r * 1.3 - px * r * 0.9 + fx * r * 0.6, cy - fy * r * 1.3 - py * r * 0.9 + fy * r * 0.6),
        ]
        pygame.draw.polygon(surf, dark, tail)
        _eyes(surf, cx, cy, r, fx, fy, px, py, 0.55, outline)
        return

    # --- AVE (paloma/ave generica) ---
    if shape == "bird":
        # ala
        pygame.draw.ellipse(surf, dark, pygame.Rect(cx - r * 1.5, cy - r * 0.4, int(r * 2.2), int(r * 0.9)))
        pygame.draw.circle(surf, body, (cx, cy), r)
        # pico triangular
        beak = [
            (cx + fx * r * 1.0, cy + fy * r * 1.0),
            (cx + fx * r * 1.7 + px * r * 0.35, cy + fy * r * 1.7 + py * r * 0.35),
            (cx + fx * r * 1.7 - px * r * 0.35, cy + fy * r * 1.7 - py * r * 0.35),
        ]
        pygame.draw.polygon(surf, (238, 190, 80), beak)
        _eyes(surf, cx, cy, r, fx, fy, px, py, 0.5, outline)
        return

    # --- GALLINA ---
    if shape == "hen":
        pygame.draw.circle(surf, body, (cx, cy), r)
        # cresta roja arriba
        comb = [
            (cx - r * 0.5, cy - r * 0.85),
            (cx - r * 0.15, cy - r * 1.6),
            (cx + r * 0.1, cy - r * 0.9),
            (cx + r * 0.5, cy - r * 1.4),
            (cx + r * 0.6, cy - r * 0.7),
        ]
        pygame.draw.polygon(surf, accent, comb)
        beak = [
            (cx + fx * r, cy + fy * r),
            (cx + fx * r * 1.5 + px * r * 0.3, cy + fy * r * 1.5 + py * r * 0.3),
            (cx + fx * r * 1.5 - px * r * 0.3, cy + fy * r * 1.5 - py * r * 0.3),
        ]
        pygame.draw.polygon(surf, (240, 176, 60), beak)
        _eyes(surf, cx, cy, r, fx, fy, px, py, 0.5, outline)
        return

    # --- CERDO ---
    if shape == "pig":
        pygame.draw.circle(surf, body, (cx, cy), r)
        # oreja triangular
        ear = [
            (cx - r * 0.7 + px * r * 0.2, cy - r * 0.7 + py * r * 0.2),
            (cx - r * 1.1 + px * r * 0.5, cy - r * 1.1 + py * r * 0.5),
            (cx - r * 0.4 + px * r * 0.6, cy - r * 0.4 + py * r * 0.6),
        ]
        pygame.draw.polygon(surf, dark, ear)
        # hocico circular al frente
        snout = (cx + fx * r * 0.7, cy + fy * r * 0.7)
        pygame.draw.circle(surf, accent, (int(snout[0]), int(snout[1])), int(r * 0.42))
        _eyes(surf, cx, cy, r, fx, fy, px, py, 0.55, outline)
        return

    # --- PERRO / GATO / RATA / y default: cuerpo redondo redondo ---
    pygame.draw.circle(surf, body, (cx, cy), r)

    # PERRO: orejas colgantes, cola y hocico
    if shape == "dog":
        for s in (-1, 1):
            ex = cx + px * r * 0.6 * s + fx * r * 0.1 - fx * r * 0.5
            ey = cy + py * r * 0.6 * s + fy * r * 0.1 - fy * r * 0.5
            droop = pygame.Rect(int(ex - r * 0.35), int(ey - r * 0.1), int(r * 0.7), int(r * 1.0))
            pygame.draw.ellipse(surf, accent, droop)
        tail = [(cx - fx * r, cy - fy * r), (cx - fx * r * 1.9 + px * r * 0.3, cy - fy * r * 1.9 + py * r * 0.3)]
        pygame.draw.line(surf, accent, tail[0], tail[1], max(2, int(r * 0.28)))
        snout = (cx + fx * r * 0.72, cy + fy * r * 0.72)
        pygame.draw.circle(surf, accent, (int(snout[0]), int(snout[1])), int(r * 0.42))
        _eyes(surf, cx + fx * r * 0.15, cy + fy * r * 0.15, r, fx, fy, px, py, 0.5, outline)
        return

    # GATO: orejas triangulares y cola fina
    if shape == "cat":
        for s in (-1, 1):
            ex = cx + px * r * 0.55 * s - fx * r * 0.4
            ey = cy + py * r * 0.55 * s - fy * r * 0.4
            ear = [(ex, ey), (ex + px * r * 0.4 * s, ey + py * r * 0.4 * s), (ex - fx * r * 0.5, ey - fy * r * 0.5)]
            pygame.draw.polygon(surf, accent, ear)
        tail = [(cx - fx * r, cy - fy * r), (cx - fx * r * 1.7 + px * r * 0.9, cy - fy * r * 1.7 + py * r * 0.9)]
        pygame.draw.line(surf, accent, tail[0], tail[1], max(2, int(r * 0.22)))
        _eyes(surf, cx, cy, r, fx, fy, px, py, 0.5, outline)
        return

    # RATA: dos orejas redondas y cola larga
    if shape == "rat":
        pygame.draw.circle(surf, accent, (int(cx + px * r * 0.6), int(cy + py * r * 0.6)), int(r * 0.55))
        pygame.draw.circle(surf, accent, (int(cx - px * r * 0.6), int(cy - py * r * 0.6)), int(r * 0.55))
        tail = [(cx - fx * r, cy - fy * r), (cx - fx * r * 1.1 + px * r * 1.4, cy - fy * r * 1.1 + py * r * 1.4)]
        pygame.draw.line(surf, accent, tail[0], tail[1], max(2, int(r * 0.22)))
        _eyes(surf, cx, cy, r, fx, fy, px, py, 0.5, outline)
        return

    # Fallback: solo ojos
    _eyes(surf, cx, cy, r, fx, fy, px, py, 0.5, outline)


# --- _eyes: dibuja los dos ojos mirando hacia "facing" ---
def _eyes(surf, cx, cy, r, fx, fy, px, py, spread, outline):
    for s in (-1, 1):
        ex = cx + fx * r * 0.45 + px * r * 0.34 * s
        ey = cy + fy * r * 0.45 + py * r * 0.34 * s
        pygame.draw.circle(surf, WHITE, (int(ex), int(ey)), max(2, int(r * 0.2)))
        px2 = int(ex + fx * r * 0.1)
        py2 = int(ey + fy * r * 0.1)
        pygame.draw.circle(surf, (30, 30, 36), (px2, py2), max(1, int(r * 0.1)))


# ============================================================================
# draw_hp_bar: barra de vida simple.
#   cx, top -> centro horizontal y borde superior
#   w, h    -> ancho y alto
#   frac    -> 0..1 (fraccion de vida)
#   color   -> color de la parte llena
# ============================================================================
def draw_hp_bar(surf, cx, top, w, h, frac, color):
    frac = max(0.0, min(1.0, frac))
    x = int(cx - w / 2)
    # borde oscuro exterior
    pygame.draw.rect(surf, (16, 16, 22), (x - 1, int(top) - 1, int(w) + 2, int(h) + 2), border_radius=3)
    # fondo gris
    pygame.draw.rect(surf, (40, 40, 50), (x, int(top), int(w), int(h)), border_radius=2)
    # parte llena
    if frac > 0:
        pygame.draw.rect(surf, color, (x, int(top), int(w * frac), int(h)), border_radius=2)
