import os
from pathlib import Path

# Parámetros de Audio
FRECUENCIA_MUESTREO = 16000  # Hz (Estándar para voz humana)
DURACION_GRABACION = 2       # Segundos
N_MUESTRAS = FRECUENCIA_MUESTREO * DURACION_GRABACION

# Parámetros de MFCC (Características)
N_MFCC = 40                  # Número de coeficientes a extraer
N_FFT = 2048                 # Ventana de análisis FFT
HOP_LENGTH = 512             # Desplazamiento de ventana

# Gestión de Rutas
BASE_DIR = Path(__file__).parent.parent
DATA_DIR = BASE_DIR / "data"
MODEL_DIR = BASE_DIR / "modelos"
MODEL_PATH = MODEL_DIR / "modelo_eigenvoice.pkl"

# Asegurar que existan directorios críticos
DATA_DIR.mkdir(exist_ok=True)
MODEL_DIR.mkdir(exist_ok=True)

# Configuración de Detección de Voz (VAD)
UMBRAL_SILENCIO = 0.02  # Amplitud RMS mínima para considerar que hay voz (Ajustar según micrófono)

# Configuración de Reconocimiento de Locutor Desconocido
UMBRAL_CONFIANZA = 0.75 # Si la confianza más alta < UMBRAL, clasificar como 'desconocido'
