import signal
import sys
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class GracefulKiller:
    kill_now = False

    def __init__(self):
        signal.signal(signal.SIGINT, self.exit_gracefully)
        signal.signal(signal.SIGTERM, self.exit_gracefully)

    def exit_gracefully(self, signum, frame):
        # Solo marcamos la bandera para salir del bucle while en main_cli.py
        # No forzamos sys.exit(0) aquí inmediatamente para permitir
        # que el bucle termine su iteración actual y cierre recursos si es necesario.
        self.kill_now = True
        print("\n🛑 Interrupción detectada. Saliendo suavemente...")
