import librosa
import numpy as np
from src.config import FRECUENCIA_MUESTREO, N_MFCC, N_FFT, HOP_LENGTH

def extraer_caracteristicas(audio):
    """
    Extrae un vector de características robusto e invariante temporalmente.
    Maneja audios cortos aplicando padding a los MFCCs si es necesario.
    """
    if audio is None or len(audio) < N_FFT:
        return None

    try:
        # 1. Pre-énfasis
        y_proc = librosa.effects.preemphasis(audio, coef=0.97)

        # 2. Extracción de MFCC
        mfccs = librosa.feature.mfcc(y=y_proc, 
                                     sr=FRECUENCIA_MUESTREO, 
                                     n_mfcc=N_MFCC, 
                                     n_fft=N_FFT, 
                                     hop_length=HOP_LENGTH) 
        min_width = 9
        if mfccs.shape[1] < min_width:
            pad_width = min_width - mfccs.shape[1]
            # Rellenar repitiendo el borde (edge padding)
            mfccs = np.pad(mfccs, ((0, 0), (0, pad_width)), mode='edge')
        # -------------------------------------------------------

        # 3. Cálculo de Derivadas (Deltas)
        delta_mfcc = librosa.feature.delta(mfccs)
        delta2_mfcc = librosa.feature.delta(mfccs, order=2)

        # 4. Statistical Pooling
        means = np.concatenate([
            np.mean(mfccs, axis=1),
            np.mean(delta_mfcc, axis=1),
            np.mean(delta2_mfcc, axis=1)
        ])

        stds = np.concatenate([
            np.std(mfccs, axis=1),
            np.std(delta_mfcc, axis=1),
            np.std(delta2_mfcc, axis=1)
        ])

        # 5. Concatenación Final
        feature_vector = np.concatenate([means, stds])
        
        return feature_vector

    except Exception as e:
        # Imprimir el error específico pero no romper el flujo
        print(f"⚠️ Error procesando muestra: {e}") 
        return None
