# ============================================================================
# main.py - PUNTO DE ENTRADA DEL JUEGO
# ----------------------------------------------------------------------------
# Es lo primero que corre. Se encarga de:
#   1. Detectar si se pidio modo "headless" (sin ventana, para pruebas).
#   2. Inicializar pygame y el audio.
#   3. Crear la carpeta de assets si no existe.
#   4. Arrancar el juego (game.Game).
#
# Uso normal:      python main.py
# Uso de prueba:   python main.py --headless --frames 400
# ============================================================================

import os
import sys


def main():
    # --- Modo headless: corre sin mostrar ventana (util para tests) ---
    # Se activa con "--headless" o con la variable de entorno GAME_HEADLESS=1.
    headless = "--headless" in sys.argv or os.environ.get("GAME_HEADLESS") == "1"

    # --- Cantidad de cuadros a correr en headless (--frames N) ---
    # Si no se pasa, frames=None => corre para siempre (hasta cerrar la ventana).
    frames = None
    if "--frames" in sys.argv:
        try:
            frames = int(sys.argv[sys.argv.index("--frames") + 1])
        except (IndexError, ValueError):
            frames = 600

    # --- Forzar drivers "dummy" de SDL si estamos en headless ---
    # Asi no hace falta pantalla ni placa de sonido real.
    if headless and "SDL_VIDEODRIVER" not in os.environ:
        os.environ["SDL_VIDEODRIVER"] = "dummy"
        os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

    # --- Inicializar pygame y audio (el audio puede fallar y no pasa nada) ---
    import pygame
    pygame.init()
    try:
        pygame.mixer.init()
    except pygame.error:
        pass

    # --- Asegurar que existan las carpetas de assets (animales/, mapas/) ---
    import assets
    assets.ensure_dirs()

    # --- Importar y ejecutar el juego ---
    # Se importa aca adentro para que pygame ya este inicializado.
    from game import Game
    Game(headless=headless, max_frames=frames).run()


if __name__ == "__main__":
    main()
