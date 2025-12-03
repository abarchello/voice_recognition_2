import joblib
import numpy as np
import torch
from sklearn.decomposition import TruncatedSVD
from sklearn.svm import SVC
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from src.config import MODEL_PATH

class TorchSVD:
    """
    Implementación personalizada de SVD usando PyTorch para aceleración GPU.
    Compatible con la interfaz de sklearn (fit/transform).
    """
    def __init__(self, n_components):
        self.n_components = n_components
        self.components_ = None
        self.explained_variance_ratio_ = None
        self.mean_ = None
        # Detectar dispositivo (CUDA > CPU)
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        print(f"🚀 Acelerador SVD: {self.device}")

    def fit(self, X, y=None):
        X_tensor = torch.as_tensor(X, dtype=torch.float32, device=self.device)
        
        # Centrar datos (equivalente a StandardScaler parcial)
        self.mean_ = torch.mean(X_tensor, dim=0)
        X_centered = X_tensor - self.mean_

        # Calcular SVD: U, S, Vh = svd(X)
        # Usamos 'reduced' para eficiencia
        try:
            U, S, Vh = torch.linalg.svd(X_centered, full_matrices=False)
        except RuntimeError:
            # Fallback a CPU si falta memoria en GPU
            X_centered = X_centered.cpu()
            U, S, Vh = torch.linalg.svd(X_centered, full_matrices=False)
            self.device = torch.device("cpu")

        # Guardar componentes principales (Eigenvoices)
        self.components_ = Vh[:self.n_components]  # (n_components, n_features)
        
        # Calcular varianza explicada (aprox)
        eigvals = (S ** 2) / (X.shape[0] - 1)
        total_var = torch.sum(eigvals)
        self.explained_variance_ratio_ = (eigvals[:self.n_components] / total_var).cpu().numpy()
        
        return self

    def transform(self, X):
        X_tensor = torch.as_tensor(X, dtype=torch.float32, device=self.device)
        X_centered = X_tensor - self.mean_.to(self.device)
        
        # Proyección: X_new = X_centered @ V.T
        X_transformed = torch.matmul(X_centered, self.components_.T)
        return X_transformed.cpu().numpy()

    def fit_transform(self, X, y=None):
        self.fit(X)
        return self.transform(X)


class EigenVoiceModel:
    def __init__(self, n_componentes=10):
        """
        Inicializa el modelo. Usa PyTorch para SVD si es posible, 
        o sklearn estándar si no.
        """
        # Intentamos usar TorchSVD si torch está disponible y hay GPU (o incluso CPU torch es rápido)
        # Pero para mantener compatibilidad total con el pipeline de sklearn,
        # encapsulamos TorchSVD como un paso del pipeline.
        
        # Nota: Torch suele ser más rápido para matrices grandes (>1000 filas).
        # Para datasets pequeños, sklearn puro es muy eficiente.
        
        if torch.cuda.is_available():
             svd_step = TorchSVD(n_components=n_componentes)
        else:
             svd_step = TruncatedSVD(n_components=n_componentes)

        self.pipeline = Pipeline([
            ('scaler', StandardScaler()),
            ('svd', svd_step),
            ('svm', SVC(kernel='rbf', probability=True))
        ])
        self.entrenado = False

    def entrenar(self, X, y):
        # Ajuste dinámico de componentes según la cantidad de datos disponibles
        # Intentamos subir a 60 componentes para capturar más detalle (aprox 1/4 del vector original), 
        # pero respetando los límites matemáticos (n_samples - 1)
        n_samples, n_features = X.shape
        max_components = min(n_samples - 1, n_features - 1)
        nuevo_n = min(60, max_components)
        
        # Evitar n_components <= 0 si hay muy muy pocos datos
        if nuevo_n < 2: nuevo_n = 2
        
        svd_step = self.pipeline.named_steps['svd']
        svd_step.n_components = nuevo_n
        
        print(f"🧠 Entrenando modelo con {len(X)} muestras y {X.shape[1]} características...")
        print(f"   -> Ajustando componentes SVD a: {nuevo_n} (dinámico)")
        
        self.pipeline.fit(X, y)
        self.entrenado = True
        print("✅ Entrenamiento completado.")
        
        # Mostrar varianza explicada
        if hasattr(svd_step, 'explained_variance_ratio_'):
             var_sum = np.sum(svd_step.explained_variance_ratio_)
             print(f"📊 Varianza explicada por {svd_step.n_components} componentes: {var_sum:.2%}")

    def predecir(self, X):
        if not self.entrenado:
            raise Exception("El modelo no está entrenado.")
        
        prediccion = self.pipeline.predict(X)
        probs = self.pipeline.predict_proba(X)
        probabilidad_max = np.max(probs, axis=1)
        
        return prediccion, probabilidad_max

    def guardar(self):
        joblib.dump(self.pipeline, MODEL_PATH)
        print(f"💾 Modelo guardado en {MODEL_PATH}")

    def cargar(self):
        try:
            self.pipeline = joblib.load(MODEL_PATH)
            self.entrenado = True
            print(f"📂 Modelo cargado desde {MODEL_PATH}")
            # Re-verificar dispositivo al cargar por si cambió el entorno
            svd = self.pipeline.named_steps['svd']
            if isinstance(svd, TorchSVD):
                device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
                svd.device = device
                print(f"   -> Backend SVD: PyTorch ({device})")
            return True
        except FileNotFoundError:
            print("⚠️ No se encontró un modelo previo.")
            return False
        except Exception as e:
            # Capturar errores de incompatibilidad GPU/CPU (RuntimeError de Torch)
            if "CUDA" in str(e) or "device" in str(e):
                print("⚠️ El modelo detectado fue entrenado en GPU pero no hay CUDA disponible.")
                print("   -> El modelo actual es incompatible. Por favor, RE-ENTRENE (Opción 2).")
            else:
                print(f"⚠️ Error cargando modelo corrupto o incompatible: {e}")
            return False