# ============================================================================
# ui.py - INTERFAZ (fuentes, texto, paneles, minimapa)
# ----------------------------------------------------------------------------
# Helpers de dibujo para menus/HUD: tipografias, dibujar texto, paneles con
# borde, oscurecer la pantalla y el minimapa de la esquina.
# ============================================================================

import pygame
from settings import WIDTH, HEIGHT, TEXT, TEXT_DIM, GOLD, WHITE


# --- Fonts: junta todas las tipografias usadas (se crean una sola vez) ---
class Fonts:
    def __init__(self):
        self.title = pygame.font.SysFont("consolas", 56, bold=True)
        self.big = pygame.font.SysFont("consolas", 34, bold=True)
        self.mid = pygame.font.SysFont("consolas", 24, bold=True)
        self.small = pygame.font.SysFont("consolas", 18)
        self.tiny = pygame.font.SysFont("consolas", 15)


# --- text: dibuja texto y devuelve el rectangulo ocupado ---
#   size  -> cual fuente usar ("title", "big", "mid", "small", "tiny")
#   center-> si True, (x,y) es el centro; si False, la esquina superior izq.
def text(surf, fonts, msg, size, x, y, color=TEXT, center=False,
         center_y=False, align_right=False):
    f = getattr(fonts, size)
    img = f.render(msg, True, color)
    rect = img.get_rect()
    if center:
        rect.center = (x, y)
    else:
        if align_right:
            rect.right = x
        else:
            rect.left = x
        if center_y:
            rect.centery = y
        else:
            rect.top = y
    surf.blit(img, rect)
    return rect


# --- panel: rectangulo relleno con borde redondeado (para cajas de UI) ---
def panel(surf, rect, fill=(34, 32, 42), border=(70, 66, 84), radius=10, width=2):
    pygame.draw.rect(surf, fill, rect, border_radius=radius)
    pygame.draw.rect(surf, border, rect, width=width, border_radius=radius)


# --- dim_screen: oscurece toda la pantalla (para pausas/menus) ---
def dim_screen(surf, alpha=180):
    ov = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    ov.fill((0, 0, 0, alpha))
    surf.blit(ov, (0, 0))


# ============================================================================
# draw_minimap: dibuja el minimapa arriba a la derecha.
#   rooms   -> diccionario de salas
#   current -> coordenada (gx,gy) de la sala actual
# Colores: rojo=jefe, verde=limpia, marron=con enemigos; dorado=borde actual.
# ============================================================================
def draw_minimap(surf, fonts, rooms, current):
    cell = 14   # tamano de cada sala en el minimapa
    gap = 4     # separacion entre salas
    coords = list(rooms.keys())
    # Limites de la grilla para saber cuantas columnas/filas dibujar
    minx = min(c[0] for c in coords)
    miny = min(c[1] for c in coords)
    maxx = max(c[0] for c in coords)
    maxy = max(c[1] for c in coords)
    cols = maxx - minx + 1
    rows = maxy - miny + 1
    w = cols * (cell + gap) + gap
    h = rows * (cell + gap) + gap
    x0 = WIDTH - w - 16   # pegado al borde derecho
    y0 = 16
    panel(surf, pygame.Rect(x0, y0, w, h), fill=(20, 19, 26), border=(70, 66, 84), radius=8, width=2)
    # Dibuja cada sala como un cuadradito de color
    for (gx, gy), room in rooms.items():
        rx = x0 + gap + (gx - minx) * (cell + gap)
        ry = y0 + gap + (gy - miny) * (cell + gap)
        r = pygame.Rect(rx, ry, cell, cell)
        if room.boss:
            col = (150, 60, 60)      # jefe
        elif room.cleared:
            col = (70, 120, 90)      # limpia
        else:
            col = (120, 96, 60)      # con enemigos
        pygame.draw.rect(surf, col, r, border_radius=3)
        # Resalta la sala actual con borde dorado
        if (gx, gy) == current:
            pygame.draw.rect(surf, GOLD, r, width=2, border_radius=3)
