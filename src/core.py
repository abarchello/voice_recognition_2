import numpy as np
import scipy.io.wavfile as wav
from collections import Counter
from pathlib import Path
from joblib import Parallel, delayed
from src import config, audio_io, features
from src.model import EigenVoiceModel

def inicializar_entorno_usuario(nombre_usuario):
    """Prepara el directorio para un nuevo usuario."""
    user_dir = config.DATA_DIR / nombre_usuario
    user_dir.mkdir(exist_ok=True)
    return user_dir

def guardar_muestras(nombre_usuario, lista_audios):
    """Guarda una lista de arrays de audio en la carpeta del usuario."""
    user_dir = inicializar_entorno_usuario(nombre_usuario)
    count = len(list(user_dir.glob("*.wav")))
    
    for i, audio in enumerate(lista_audios):
        filename = user_dir / f"sample_core_{count + i + 1}.wav"
        wav.write(filename, config.FRECUENCIA_MUESTREO, audio)
        
    return len(lista_audios)

def procesar_archivo_worker(wav_file, label):
    """
    Función auxiliar para paralelismo.
    Lee un archivo, extrae features y retorna (feature_vector, label).
    """
    try:
        audio = audio_io.leer_audio(wav_file)
        if audio is not None:
            feat = features.extraer_caracteristicas(audio)
            if feat is not None:
                return feat, label
    except Exception:
        pass
    return None

def ejecutar_entrenamiento():
    """Orquesta todo el proceso de entrenamiento con paralelismo CPU."""
    X = []
    y = []
    
    users = [d for d in config.DATA_DIR.iterdir() if d.is_dir()]
    if not users:
        return False, "No hay directorios de usuarios en 'data/'.", {}

    # 1. Recolectar lista de tareas (archivos a procesar)
    tasks = []
    for user_path in users:
        label = user_path.name
        for wav_file in user_path.glob("*.wav"):
            tasks.append((wav_file, label))

    if not tasks:
        return False, "No se encontraron archivos .wav.", {}

    print(f"\n🚀 Iniciando extracción paralela de características ({len(tasks)} archivos)...")
    
    # 2. Ejecución Paralela (Backend 'threading' para estabilidad en Windows)
    # Usamos hilos en lugar de procesos. Evita el caos de PIDs zombies y resource_tracker.
    results = Parallel(n_jobs=-1, backend='threading')(
        delayed(procesar_archivo_worker)(f, l) for f, l in tasks
    )
    
    # 3. Filtrar resultados válidos
    for res in results:
        if res is not None:
            feat, label = res
            X.append(feat)
            y.append(label)
    
    if not X:
        return False, "Fallo al extraer características válidas.", {}

    X = np.array(X)
    y = np.array(y)

    # 4. Validar Clases
    unique_labels = np.unique(y)
    if len(unique_labels) < 2:
        return False, f"Insuficientes locutores ({len(unique_labels)}). Se requieren al menos 2.", {"clases_actuales": unique_labels}

    # 5. Entrenar Modelo (Usará GPU si está disponible en model.py)
    n_components = min(len(X)-1, 10)
    model = EigenVoiceModel(n_componentes=n_components)
    
    try:
        model.entrenar(X, y)
        model.guardar()
        
        svd = model.pipeline.named_steps['svd']
        if hasattr(svd, 'explained_variance_ratio_'):
            var_sum = np.sum(svd.explained_variance_ratio_)
        else:
            var_sum = 0.0
        
        return True, "Entrenamiento exitoso.", {
            "muestras_totales": len(X),
            "num_locutores": len(unique_labels),
            "varianza_explicada": var_sum
        }
    except Exception as e:
        return False, f"Error durante el entrenamiento: {str(e)}", {}

def predecir_locutor(modelo, audio):
    """
    Recibe audio crudo y retorna predicción puntual (nombre_predicho, confianza, energia_rms).
    Si la confianza es baja, predice 'desconocido'.
    """
    if audio is None: return "desconocido", 0.0, 0.0
    
    rms = np.sqrt(np.mean(audio**2))
    feat = features.extraer_caracteristicas(audio)
    
    if feat is None: return "desconocido", 0.0, rms

    feat = feat.reshape(1, -1)
    nombre, prob_raw = modelo.predecir(feat)
    
    confianza = prob_raw[0]
    
    if confianza < config.UMBRAL_CONFIANZA:
        return "desconocido", confianza, rms
    else:
        return nombre[0], confianza, rms

def analizar_archivo_por_votacion(modelo, ruta_archivo):
    """
    Analiza archivos de cualquier duración (MP3, WAV, etc).
    Si es largo, lo segmenta y realiza una votación mayoritaria.
    """
    audio_completo = audio_io.leer_audio(ruta_archivo)
    if audio_completo is None:
        return None
        
    duracion_segundos = len(audio_completo) / config.FRECUENCIA_MUESTREO
    
    # CASO 1: Audio Corto (< 4 seg) -> Predicción Directa
    if duracion_segundos < 4.0:
        nombre, conf, _ = predecir_locutor(modelo, audio_completo)
        return {
            "modo": "directo",
            "ganador": nombre,
            "confianza": conf,
            "duracion": duracion_segundos
        }

    # CASO 2: Audio Largo -> Segmentación y Votación
    fragmentos = audio_io.fragmentar_audio_largo(audio_completo)
    votos = []
    
    for frag in fragmentos:
        nombre, _, _ = predecir_locutor(modelo, frag)
        votos.append(nombre)
            
    if not votos:
        return None
    
    # Filtrar 'desconocido' para el cálculo de confianza promedio si un conocido gana
    # (Opcional: decidir si 'desconocido' cuenta como voto válido para diluir confianza)
    # En este diseño, 'desconocido' es un voto más.

    # Calcular ganador por mayoría
    conteo = Counter(votos)
    ganador, num_votos_ganador = conteo.most_common(1)[0]
    
    confianza_global = num_votos_ganador / len(votos) 
    
    return {
        "modo": "votacion",
        "ganador": ganador,
        "confianza": confianza_global,
        "duracion": duracion_segundos,
        "detalles": dict(conteo),
        "total_fragmentos": len(votos)
    }