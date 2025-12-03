import warnings
import sounddevice as sd
import soundcard as sc
from soundcard import SoundcardRuntimeWarning
import librosa
import numpy as np
import scipy.io.wavfile as wav
import scipy.signal 
from src.config import FRECUENCIA_MUESTREO, DURACION_GRABACION, N_MUESTRAS

# # Ignorar warnings de discontinuidad de soundcard (comunes en loopback)
warnings.filterwarnings("ignore", category=SoundcardRuntimeWarning)

# --- CLASES DE ADAPTACIÓN ---
class LoopbackDevice:
    """
    Clase envoltorio para compatibilidad con la UI de main_cli.py.
    Usa soundcard internamente.
    """
    def __init__(self, sc_mic, index):
        self.sc_mic = sc_mic
        self.id = index
        self.name = sc_mic.name
    
    def __repr__(self):
        return f"<LoopbackDevice {self.name}>"

def listar_parlantes_sistema():
    """
    Lista los micrófonos del sistema usando SoundCard, 
    que incluye nativamente los Loopback de los parlantes (WASAPI).
    """
    dispositivos_candidatos = []
    try:
        # soundcard lista los "microfonos" disponibles. 
        # En Windows/WASAPI, esto incluye los loopbacks si se usa get_microphones(include_loopback=True)
        # Ojo: soundcard maneja esto automáticamente mejor que sounddevice para loopback.
        mics = sc.all_microphones(include_loopback=True)
        
        for i, mic in enumerate(mics):
            # Filtramos para quedarnos preferiblemente con los que parecen loopback o son útiles
            # Pero mostramos todos para que el usuario elija.
            if mic.isloopback:
                 dispositivos_candidatos.append(LoopbackDevice(mic, i))
            
    except Exception as e:
        print(f"Error listando dispositivos soundcard: {e}")
        
    return dispositivos_candidatos

def recortar_silencio(audio, top_db=20):
    """
    Elimina el silencio inicial y final de una señal de audio.
    
    Args:
        audio (np.array): Señal de entrada.
        top_db (float): Umbral en decibeles bajo el pico para considerar silencio.
                        (Mayor valor = más agresivo recortando).
    """
    if audio is None or len(audio) == 0:
        return None
        
    # librosa.effects.trim retorna (audio_recortado, indice_trim)
    # Solo nos interesa el audio.
    audio_trim, _ = librosa.effects.trim(audio, top_db=top_db)

    # Validación post-recorte: Si se recorta todo (silencio absoluto), devolver None
    # Bajamos a 1600 muestras (0.1s) para permitir modos de "tiempo real" rápido.
    if len(audio_trim) < 1600:
        return None
    return audio_trim

def grabar_audio_live(nombre_archivo: str = None, duracion=DURACION_GRABACION):
    """Graba audio (micrófono default), elimina silencios y guarda."""
    print(f"🎙️  Grabando por {duracion} segundos...")
    try:
        audio = sd.rec(int(duracion * FRECUENCIA_MUESTREO), 
                       samplerate=FRECUENCIA_MUESTREO, 
                       channels=1, 
                       dtype='float32')
        sd.wait()
        print("✅ Grabación finalizada.")
        
        audio = audio.flatten()

        # Pre-procesamiento: Recortar Silencio
        # Esto asegura que no guardemos 2 segundos de "nada" si el usuario habla rápido.
        audio_procesado = recortar_silencio(audio)
        
        if audio_procesado is None:
            print("⚠️ Advertencia: No se detectó voz suficiente.")
            return None

        # Normalización de Amplitud (Peak Normalization)
        # Crucial: Evita que hablar más fuerte confunda al modelo
        audio_procesado = librosa.util.normalize(audio_procesado)

        if nombre_archivo:
            wav.write(nombre_archivo, FRECUENCIA_MUESTREO, audio_procesado)
            print(f"💾 Archivo guardado en: {nombre_archivo}")

        return audio_procesado

    except Exception as e:
        print(f"❌ Error al grabar audio: {e}")
        return None

def grabar_trama(duracion, device_index=None):
    """
    Graba un fragmento con sounddevice desde el micrófono estándar.
    """
    try:
        audio = sd.rec(int(duracion * FRECUENCIA_MUESTREO), 
                       samplerate=FRECUENCIA_MUESTREO, 
                       channels=1, 
                       device=device_index,
                       dtype='float32')
        sd.wait()
        audio = audio.flatten()

        # Intentar recortar. Si es puro silencio, recortar_silencio retorna None.
        # En modo monitor, a veces preferimos retornar el audio crudo si es muy bajo,
        # pero para predecir necesitamos señal limpia.
        return recortar_silencio(audio, top_db=25) 
    except Exception:
        return None

def generador_trama_sistema(duracion, device):
    """
    Generador que usa SoundCard para grabar del loopback.
    """
    if not isinstance(device, LoopbackDevice):
        print(f"Error: Dispositivo incompatible {type(device)}")
        return

    mic = device.sc_mic
    SR_CAPTURA = 48000 # Soundcard suele usar 44.1 o 48k por defecto
    num_frames = int(duracion * SR_CAPTURA)
    
    print(f"   (Iniciando Stream SoundCard Loopback en {device.name}...)")
    
    try:
        with mic.recorder(samplerate=SR_CAPTURA, channels=1) as recorder:
            while True:
                # Soundcard devuelve float32 por defecto
                audio = recorder.record(num_frames)
                audio = audio.flatten()
                
                # Resamplear
                if SR_CAPTURA != FRECUENCIA_MUESTREO:
                    if SR_CAPTURA % FRECUENCIA_MUESTREO == 0:
                         factor = int(SR_CAPTURA // FRECUENCIA_MUESTREO)
                         audio = scipy.signal.decimate(audio, factor)
                    else:
                         audio = librosa.resample(audio, orig_sr=SR_CAPTURA, target_sr=FRECUENCIA_MUESTREO)

                yield audio
                
    except Exception as e:
        print(f"\n❌ Error en stream soundcard: {e}")
        return

def leer_audio(ruta_archivo):
    """
    Lee archivo .wav, convierte a mono, re-muestrea y recorta silencios.
    Ya NO fuerza una longitud exacta (padding) porque features.py usa estadística.
    """
    try:
        # Cargar audio
        audio, _ = librosa.load(ruta_archivo, sr=FRECUENCIA_MUESTREO, mono=True)

        # Limpieza DSP: Recortar silencios
        audio = recortar_silencio(audio)
        

        if audio is not None:
            # Normalizar siempre al leer para consistencia
            audio = librosa.util.normalize(audio)
        
        return audio
    except Exception as e:
        print(f"❌ Error leyendo archivo {ruta_archivo}: {e}")
        return None

def fragmentar_audio_largo(audio_largo):
    """
    Corta un audio largo en segmentos. 
    Nota: Aquí SÍ mantenemos longitud fija para generar dataset consistente,
    pero cada fragmento pasará luego por features.py que es robusto.
    """
    if audio_largo is None: return []

    fragmentos = []
    total_muestras = len(audio_largo)

    # Recorrer el audio saltando de N_MUESTRAS en N_MUESTRAS
    for i in range(0, total_muestras, N_MUESTRAS):
        segmento = audio_largo[i : i + N_MUESTRAS]
        # Aceptar si tiene al menos 50% de la duración esperada
        if len(segmento) > N_MUESTRAS // 2:
            # Si es el último trozo y es corto, hacemos pad (opcional, pero limpio)
            if len(segmento) < N_MUESTRAS:
                 segmento = np.pad(segmento, (0, N_MUESTRAS - len(segmento)), 'constant')
            fragmentos.append(segmento)

    return fragmentos

def cargar_y_fragmentar(ruta_archivo):
    try:
        print(f"📂 Procesando archivo externo: {ruta_archivo}")
        audio, _ = librosa.load(ruta_archivo, sr=FRECUENCIA_MUESTREO, mono=True)
        # Limpiamos el audio completo antes de fragmentar
        audio = recortar_silencio(audio)
        return fragmentar_audio_largo(audio)
    except Exception as e:
        print(f"❌ Error procesando archivo externo: {e}")
        return []
