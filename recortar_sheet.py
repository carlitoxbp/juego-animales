# ============================================================================
# recortar_sheet.py - HERRAMIENTA PARA CORTAR UNA HOJA DE SPRITES
# ----------------------------------------------------------------------------
# Toma una imagen con varios perros/animales en una cuadricula, le quita el
# fondo y guarda cada sprite recortado en assets/animales/<nombre>_N.png.
#
# Uso:
#   python recortar_sheet.py <hoja.png> <cols> <filas> [nombre] [checker|sat|none]
# Ejemplo:
#   python recortar_sheet.py perrocallejero.png 8 8 callejero checker
#
# Ademas guarda "preview_sheet.png": la imagen "limpia" con la rejilla azul y
# un recuadro rojo por cada sprite detectado (para revisar el corte a ojo).
# ============================================================================

import os
import sys
import pygame

pygame.init()
pygame.display.set_mode((1, 1))   # surface dummy (no abre ventana)

# --- Rutas de salida ---
BASE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(BASE, "assets", "animales")   # donde se guardan los sprites
PREVIEW = os.path.join(BASE, "preview_sheet.png")   # imagen de control
MIN_ALPHA = 40   # alfa minimo para considerar un pixel "contenido"

# --- Fondo tipo "tablero de ajedrez" (los 2 grises y el tamano de cuadro) ---
CHECK_A = 202    # gris del cuadro A
CHECK_B = 235    # gris del cuadro B
CHECK_S = 16     # tamano del cuadro (px)

# --- PERILLAS (ajusta estos valores y volve a correr) ---
OFFSET_X = 0     # cuanto margen hay antes de la primera columna
OFFSET_Y = 0     # cuanto margen hay antes de la primera fila
CELL_W = None    # ancho de celda manual (None = ancho_imagen // cols)
CELL_H = None    # alto de celda manual (None = alto_imagen // filas)
INSET = 10       # px que se ignoran en cada borde de celda (come lineas/marcos)
MIN_SPRITE = 30  # descarta recortes mas chicos que esto (celdas vacias)
GRAY_TOL = 16    # cuan "gris" debe ser un pixel (max-min) para ser fondo
VAL_TOL = 26     # tolerancia de brillo contra CHECK_A/CHECK_B para ser fondo


# ============================================================================
# remove_bg_checker: borra un fondo de tablero de ajedrez.
# Para cada pixel calcula el gris esperado segun su posicion y, si coincide
# (y es grisaceo), lo hace transparente.
# ============================================================================
def remove_bg_checker(src):
    w, h = src.get_size()
    out = pygame.Surface((w, h), pygame.SRCALPHA)
    for y in range(h):
        for x in range(w):
            r, g, b, a = src.get_at((x, y))
            mx = max(r, g, b)
            mn = min(r, g, b)
            # gris esperado segun el patron del tablero
            e = CHECK_A if ((x // CHECK_S + y // CHECK_S) % 2 == 0) else CHECK_B
            # es fondo si es grisaceo y su brillo se parece al gris esperado
            if (mx - mn) <= GRAY_TOL and abs((r + g + b) // 3 - e) <= VAL_TOL:
                out.set_at((x, y), (r, g, b, 0))
            else:
                out.set_at((x, y), (r, g, b, 255))
    return out


# ============================================================================
# remove_bg_sat: borra el fondo segun el COLOR (saturacion).
# Lo gris/descolorido se vuelve transparente; lo colorido se conserva.
# k controla cuan agresivo es (mas k = mas opaco lo poco colorido).
# ============================================================================
def remove_bg_sat(src, k=5):
    w, h = src.get_size()
    out = pygame.Surface((w, h), pygame.SRCALPHA)
    for y in range(h):
        for x in range(w):
            r, g, b, a = src.get_at((x, y))
            sat = max(r, g, b) - min(r, g, b)
            out.set_at((x, y), (r, g, b, min(255, sat * k)))
    return out


# ============================================================================
# denoise: limpia manchas sueltas. Un pixel "contenido" que tenga menos de
# min_neighbors vecinos con contenido se vuelve transparente. Se repite
# "passes" veces. Sirve para sacar el grano/motas que deja el fondo.
# ============================================================================
def denoise(surf, passes=2, min_neighbors=2):
    w, h = surf.get_size()
    for _ in range(passes):
        # mapa rapido de que pixeles tienen contenido
        opaque = [[surf.get_at((x, y))[3] >= 40 for x in range(w)] for y in range(h)]
        for y in range(h):
            for x in range(w):
                if not opaque[y][x]:
                    continue
                # cuenta vecinos con contenido (8 direcciones)
                n = 0
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        if dx == 0 and dy == 0:
                            continue
                        yy, xx = y + dy, x + dx
                        if 0 <= xx < w and 0 <= yy < h and opaque[yy][xx]:
                            n += 1
                # si esta demasiado solo, es ruido -> borrar
                if n < min_neighbors:
                    c = surf.get_at((x, y))
                    surf.set_at((x, y), (c[0], c[1], c[2], 0))
    return surf


# ============================================================================
# content_bbox: rectangulo que encierra el contenido de un surface.
# Ignora filas/columnas con muy pocos pixeles (min_count) para no agrandar
# el rectangulo por culpa de motas sueltas.
# ============================================================================
def content_bbox(surf, min_count=2):
    w, h = surf.get_size()
    cols = [0] * w
    rows = [0] * h
    for y in range(h):
        for x in range(w):
            if surf.get_at((x, y))[3] >= MIN_ALPHA:
                cols[x] += 1
                rows[y] += 1
    xs = [x for x in range(w) if cols[x] >= min_count]
    ys = [y for y in range(h) if rows[y] >= min_count]
    if not xs or not ys:
        return pygame.Rect(0, 0, 0, 0)
    return pygame.Rect(min(xs), min(ys), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1)


# ============================================================================
# split: funcion principal. Corta la hoja en celdas, quita el fondo, recorta
# cada celda a su contenido y guarda los sprites.
#   sheet_path -> ruta de la imagen
#   cols/rows  -> columnas y filas de la cuadricula
#   name       -> prefijo de los archivos de salida
#   mode       -> "checker" (tablero), "sat" (color) o "none" (sin quitar fondo)
# ============================================================================
def split(sheet_path, cols, rows, name, mode="checker"):
    src = pygame.image.load(sheet_path).convert_alpha()
    # --- 1) Quitar el fondo segun el modo ---
    if mode == "checker":
        clean = remove_bg_checker(src)
    elif mode == "sat":
        clean = remove_bg_sat(src)
    else:
        clean = src
    # --- 2) Limpiar ruido (solo si se quito fondo) ---
    if mode in ("checker", "sat"):
        clean = denoise(clean, passes=2, min_neighbors=2)
    W, H = clean.get_size()
    # --- 3) Tamano de cada celda (manual o calculado) ---
    cw = CELL_W if CELL_W else W // cols
    ch = CELL_H if CELL_H else H // rows
    os.makedirs(ASSETS, exist_ok=True)
    preview = pygame.transform.scale(clean, (W // 2, H // 2))   # preview a mitad
    saved = 0
    # --- 4) Recorrer toda la cuadricula ---
    for r in range(rows):
        for c in range(cols):
            x0 = OFFSET_X + c * cw
            y0 = OFFSET_Y + r * ch
            cell = clean.subsurface(pygame.Rect(x0, y0, cw, ch))
            # "inner": la celda sin el INSET de cada borde (para saltar marcos)
            inner = cell.subsurface(pygame.Rect(INSET, INSET, cw - 2 * INSET, ch - 2 * INSET))
            bb = content_bbox(inner)
            bb = pygame.Rect(bb.x + INSET, bb.y + INSET, bb.width, bb.height)   # vuelve a coords de la celda
            # descartar celdas casi vacias
            if bb.width < MIN_SPRITE or bb.height < MIN_SPRITE:
                continue
            # --- 5) Recortar y guardar ---
            piece = cell.subsurface(bb).copy()
            saved += 1
            out = os.path.join(ASSETS, f"{name}_{saved}.png")
            pygame.image.save(piece, out)
            # dibuja el recuadro rojo en el preview
            pygame.draw.rect(preview, (255, 60, 60), pygame.Rect((x0 + bb.x) // 2, (y0 + bb.y) // 2, bb.width // 2, bb.height // 2), 2)
            print(f"  {name}_{saved}.png  ({bb.width}x{bb.height})  celda {c},{r}")
    # --- 6) Dibujar la rejilla azul y guardar el preview ---
    for i in range(1, cols):
        pygame.draw.line(preview, (60, 120, 255), ((OFFSET_X + i * cw) // 2, 0), ((OFFSET_X + i * cw) // 2, H // 2), 1)
    for j in range(1, rows):
        pygame.draw.line(preview, (60, 120, 255), (0, (OFFSET_Y + j * ch) // 2), (W // 2, (OFFSET_Y + j * ch) // 2), 1)
    pygame.image.save(preview, PREVIEW)
    print(f"Total sprites guardados: {saved} en {ASSETS}")
    print(f"Previo con recuadros: {PREVIEW}")


# ============================================================================
# Entrada por linea de comandos
# ============================================================================
if __name__ == "__main__":
    if len(sys.argv) < 4:
        print("Uso: python recortar_sheet.py <hoja.png> <cols> <filas> [nombre] [checker|sat|none]")
        sys.exit(1)
    path = sys.argv[1]           # ruta de la hoja
    cols = int(sys.argv[2])      # columnas
    rows = int(sys.argv[3])      # filas
    name = sys.argv[4] if len(sys.argv) > 4 else "callejero"   # prefijo de salida
    mode = sys.argv[5] if len(sys.argv) > 5 else "checker"     # modo de fondo
    split(path, cols, rows, name, mode)
