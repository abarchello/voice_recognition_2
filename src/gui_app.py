import sys
import threading
from pathlib import Path
from PyQt5 import QtCore, QtGui, QtWidgets

from src import audio_io, config, core
from src.model import EigenVoiceModel


class AudioStreamWorker(QtCore.QThread):
    """Thread dedicado a emitir tramas de audio sin bloquear la UI."""

    audio_ready = QtCore.pyqtSignal(object)
    error = QtCore.pyqtSignal(str)

    def __init__(self, modo: str, duracion: float, dispositivo=None, parent=None):
        super().__init__(parent)
        self.modo = modo
        self.duracion = duracion
        self.dispositivo = dispositivo
        self._running = threading.Event()
        self._running.set()

    def stop(self):
        self._running.clear()

    def run(self):
        try:
            if self.modo == "live":
                while self._running.is_set():
                    audio = audio_io.grabar_trama(self.duracion)
                    self.audio_ready.emit(audio)
            elif self.modo == "loopback":
                generador = audio_io.generador_trama_sistema(self.duracion, self.dispositivo)
                if generador is None:
                    self.error.emit("No se pudo iniciar el generador de loopback.")
                    return
                for audio in generador:
                    if not self._running.is_set():
                        break
                    self.audio_ready.emit(audio)
        except Exception as exc:  # pragma: no cover - defensivo
            self.error.emit(str(exc))


class VoiceRecognitionApp(QtWidgets.QMainWindow):
    """Ventana principal con controles de monitoreo y acciones rápidas."""

    log_signal = QtCore.pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Reconocimiento de Locutor - GUI")
        self.resize(820, 620)

        self.modelo = EigenVoiceModel()
        self.modelo.cargar()

        self.live_worker = None
        self.loop_worker = None

        self._build_ui()
        self.log_signal.connect(self._append_log)

    # ------------------------------------------------------------------
    # Construcción de UI
    # ------------------------------------------------------------------
    def _build_ui(self):
        central = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout()

        header = QtWidgets.QLabel("🎙️ Sistema de reconocimiento de locutor")
        header.setAlignment(QtCore.Qt.AlignCenter)
        header.setStyleSheet("font-size:18px; font-weight:bold;")
        layout.addWidget(header)

        info_layout = QtWidgets.QGridLayout()

        self.lbl_speaker = QtWidgets.QLabel("Locutor detectado: -")
        self.lbl_confianza = QtWidgets.QLabel("Confianza: 0 %")
        self.lbl_volumen = QtWidgets.QLabel("Volumen (RMS): 0.000")

        self.bar_confianza = QtWidgets.QProgressBar()
        self.bar_confianza.setRange(0, 100)
        self.bar_volumen = QtWidgets.QProgressBar()
        self.bar_volumen.setRange(0, 100)

        info_layout.addWidget(self.lbl_speaker, 0, 0, 1, 2)
        info_layout.addWidget(self.lbl_confianza, 1, 0)
        info_layout.addWidget(self.bar_confianza, 1, 1)
        info_layout.addWidget(self.lbl_volumen, 2, 0)
        info_layout.addWidget(self.bar_volumen, 2, 1)

        layout.addLayout(info_layout)

        botones_layout = QtWidgets.QGridLayout()

        self.btn_recolectar = QtWidgets.QPushButton("Recolectar datos")
        self.btn_entrenar = QtWidgets.QPushButton("Entrenar modelo")
        self.btn_test_file = QtWidgets.QPushButton("Testear archivo")
        self.btn_test_live_start = QtWidgets.QPushButton("Test en vivo - Iniciar")
        self.btn_test_live_stop = QtWidgets.QPushButton("Detener vivo")
        self.btn_test_loop_start = QtWidgets.QPushButton("Test loopback - Iniciar")
        self.btn_test_loop_stop = QtWidgets.QPushButton("Detener loopback")
        self.btn_salir = QtWidgets.QPushButton("Salir")

        botones_layout.addWidget(self.btn_recolectar, 0, 0)
        botones_layout.addWidget(self.btn_entrenar, 0, 1)
        botones_layout.addWidget(self.btn_test_file, 1, 0)
        botones_layout.addWidget(self.btn_salir, 1, 1)
        botones_layout.addWidget(self.btn_test_live_start, 2, 0)
        botones_layout.addWidget(self.btn_test_live_stop, 2, 1)
        botones_layout.addWidget(self.btn_test_loop_start, 3, 0)
        botones_layout.addWidget(self.btn_test_loop_stop, 3, 1)

        layout.addLayout(botones_layout)

        loopback_layout = QtWidgets.QHBoxLayout()
        loopback_layout.addWidget(QtWidgets.QLabel("Dispositivo loopback:"))
        self.combo_loopback = QtWidgets.QComboBox()
        loopback_layout.addWidget(self.combo_loopback, 1)
        self.btn_refrescar_loopback = QtWidgets.QPushButton("Refrescar dispositivos")
        loopback_layout.addWidget(self.btn_refrescar_loopback)
        layout.addLayout(loopback_layout)

        self.log_area = QtWidgets.QTextEdit()
        self.log_area.setReadOnly(True)
        self.log_area.setMinimumHeight(200)
        layout.addWidget(self.log_area)

        central.setLayout(layout)
        self.setCentralWidget(central)

        self._connect_signals()
        self._refresh_loopbacks()

    def _connect_signals(self):
        self.btn_recolectar.clicked.connect(self._accion_recolectar)
        self.btn_entrenar.clicked.connect(self._accion_entrenar)
        self.btn_test_file.clicked.connect(self._accion_test_file)
        self.btn_test_live_start.clicked.connect(self._accion_iniciar_live)
        self.btn_test_live_stop.clicked.connect(self._accion_detener_live)
        self.btn_test_loop_start.clicked.connect(self._accion_iniciar_loopback)
        self.btn_test_loop_stop.clicked.connect(self._accion_detener_loopback)
        self.btn_salir.clicked.connect(self.close)
        self.btn_refrescar_loopback.clicked.connect(self._refresh_loopbacks)

    # ------------------------------------------------------------------
    # Utilidades de logging y UI
    # ------------------------------------------------------------------
    def _append_log(self, texto: str):
        self.log_area.append(texto)
        self.log_area.ensureCursorVisible()

    def _mostrar_error(self, mensaje: str):
        QtWidgets.QMessageBox.critical(self, "Error", mensaje)
        self.log_signal.emit(f"❌ {mensaje}")

    def _update_detalles_audio(self, nombre: str, confianza: float, rms: float):
        nombre_legible = "desconocido" if not nombre else nombre
        self.lbl_speaker.setText(f"Locutor detectado: {nombre_legible}")
        self.lbl_confianza.setText(f"Confianza: {confianza:.1%}")
        self.lbl_volumen.setText(f"Volumen (RMS): {rms:.3f}")

        self.bar_confianza.setValue(int(confianza * 100))
        escala = max(config.UMBRAL_SILENCIO * 4, 0.01)
        volumen_pct = max(0, min(int((rms / escala) * 100), 100))
        self.bar_volumen.setValue(volumen_pct)

    # ------------------------------------------------------------------
    # Acciones principales
    # ------------------------------------------------------------------
    def _accion_recolectar(self):
        nombre, ok = QtWidgets.QInputDialog.getText(self, "Nombre del locutor", "Ingrese el nombre del locutor:")
        if not ok or not nombre.strip():
            return
        nombre = nombre.strip().lower()

        metodo, ok = QtWidgets.QInputDialog.getItem(
            self,
            "Método de recolección",
            "Seleccione el método:",
            ["Grabar muestras manuales", "Grabar leyendo texto", "Importar archivo existente"],
            0,
            False,
        )
        if not ok:
            return

        if metodo == "Grabar muestras manuales":
            cantidad, ok = QtWidgets.QInputDialog.getInt(self, "Cantidad", "¿Cuántas muestras? (5-10)", 5, 1, 50, 1)
            if not ok:
                return
            self._run_thread(self._recolectar_manual, nombre, cantidad)
        elif metodo == "Grabar leyendo texto":
            self._run_thread(self._recolectar_texto, nombre)
        else:
            ruta, _ = QtWidgets.QFileDialog.getOpenFileName(self, "Seleccionar archivo", str(Path.home()), "Audio (*.wav *.mp3 *.m4a)")
            if not ruta:
                return
            self._run_thread(self._recolectar_importado, nombre, ruta)

    def _accion_entrenar(self):
        self.log_signal.emit("⚙️ Iniciando entrenamiento...")
        self._run_thread(self._entrenar_modelo)

    def _accion_test_file(self):
        ruta, _ = QtWidgets.QFileDialog.getOpenFileName(self, "Seleccionar archivo de audio", str(Path.home()), "Audio (*.wav *.mp3 *.m4a)")
        if not ruta:
            return
        self._run_thread(self._testear_archivo, ruta)

    def _accion_iniciar_live(self):
        if self.live_worker and self.live_worker.isRunning():
            self.log_signal.emit("⚠️ El monitoreo en vivo ya está activo.")
            return
        duracion, ok = QtWidgets.QInputDialog.getDouble(
            self,
            "Intervalo de escucha",
            "Velocidad de refresco (s):",
            config.DURACION_GRABACION,
            0.5,
            10.0,
            decimals=2,
        )
        if not ok:
            return
        self.live_worker = AudioStreamWorker("live", duracion)
        self.live_worker.audio_ready.connect(self._procesar_audio)
        self.live_worker.error.connect(self._mostrar_error)
        self.live_worker.start()
        self.log_signal.emit(f"🔴 Escucha activa iniciada (cada {duracion}s)")

    def _accion_detener_live(self):
        if self.live_worker:
            self.live_worker.stop()
            self.live_worker.wait()
            self.live_worker = None
            self.log_signal.emit("⏹️ Escucha activa detenida.")

    def _accion_iniciar_loopback(self):
        if self.loop_worker and self.loop_worker.isRunning():
            self.log_signal.emit("⚠️ El monitoreo de loopback ya está activo.")
            return
        idx = self.combo_loopback.currentIndex()
        if idx < 0:
            self._mostrar_error("No hay dispositivos de loopback disponibles.")
            return
        dispositivo = self.combo_loopback.currentData()
        self.loop_worker = AudioStreamWorker("loopback", config.DURACION_GRABACION, dispositivo)
        self.loop_worker.audio_ready.connect(self._procesar_audio)
        self.loop_worker.error.connect(self._mostrar_error)
        self.loop_worker.start()
        self.log_signal.emit(f"🎧 Monitoreando dispositivo: {dispositivo.name}")

    def _accion_detener_loopback(self):
        if self.loop_worker:
            self.loop_worker.stop()
            self.loop_worker.wait()
            self.loop_worker = None
            self.log_signal.emit("⏹️ Loopback detenido.")

    # ------------------------------------------------------------------
    # Trabajo en segundo plano
    # ------------------------------------------------------------------
    def _run_thread(self, target, *args):
        hilo = threading.Thread(target=self._thread_wrapper, args=(target, *args), daemon=True)
        hilo.start()

    def _thread_wrapper(self, target, *args):
        try:
            target(*args)
        except Exception as exc:  # pragma: no cover - defensivo
            self.log_signal.emit(f"❌ Error: {exc}")
            QtCore.QMetaObject.invokeMethod(
                self,
                "_mostrar_error",
                QtCore.Qt.QueuedConnection,
                QtCore.Q_ARG(str, str(exc)),
            )

    def _recolectar_manual(self, nombre: str, cantidad: int):
        user_dir = core.inicializar_entorno_usuario(nombre)
        for i in range(cantidad):
            filename = user_dir / f"sample_manual_{i+1}.wav"
            self.log_signal.emit(f"🎙️ Grabando muestra {i+1}/{cantidad}...")
            audio_io.grabar_audio_live(str(filename))
        self.log_signal.emit(f"✅ Se guardaron {cantidad} muestras nuevas para '{nombre}'.")

    def _recolectar_texto(self, nombre: str):
        self.log_signal.emit("📖 Iniciando lectura del texto de referencia...")
        audio_largo = audio_io.grabar_audio_live(duracion=15)
        lista = audio_io.fragmentar_audio_largo(audio_largo) if audio_largo is not None else []
        if lista:
            n = core.guardar_muestras(nombre, lista)
            self.log_signal.emit(f"✅ Se guardaron {n} muestras nuevas para '{nombre}'.")
        else:
            self.log_signal.emit("⚠️ No se generaron muestras válidas.")

    def _recolectar_importado(self, nombre: str, ruta: str):
        lista = audio_io.cargar_y_fragmentar(ruta)
        if lista:
            n = core.guardar_muestras(nombre, lista)
            self.log_signal.emit(f"✅ Se guardaron {n} muestras importadas para '{nombre}'.")
        else:
            self.log_signal.emit("⚠️ No se pudieron procesar fragmentos del archivo seleccionado.")

    def _entrenar_modelo(self):
        exito, mensaje, meta = core.ejecutar_entrenamiento()
        if exito:
            detalle = (
                f"✅ {mensaje}\n"
                f"   - Muestras procesadas: {meta['muestras_totales']}\n"
                f"   - Locutores detectados: {meta['num_locutores']}\n"
                f"   - Varianza explicada: {meta['varianza_explicada']:.1%}"
            )
            self.log_signal.emit(detalle)
        else:
            if meta:
                self.log_signal.emit(f"❌ {mensaje} | Locutores: {meta.get('clases_actuales', [])}")
            else:
                self.log_signal.emit(f"❌ {mensaje}")
            QtCore.QMetaObject.invokeMethod(
                self,
                "_mostrar_error",
                QtCore.Qt.QueuedConnection,
                QtCore.Q_ARG(str, mensaje),
            )

    def _testear_archivo(self, ruta: str):
        if not self.modelo.entrenado and not self.modelo.cargar():
            self._mostrar_error("No hay modelo entrenado disponible.")
            return
        resultado = core.analizar_archivo_por_votacion(self.modelo, ruta)
        if not resultado:
            self.log_signal.emit("❌ No se pudo procesar el archivo o no contenía voz suficiente.")
            return
        resumen = [
            "🔮 Resultado de archivo:",
            f"   Ganador: {resultado['ganador']}",
            f"   Confianza: {resultado['confianza']:.1%}",
            f"   Duración: {resultado['duracion']:.2f}s",
        ]
        if resultado.get("modo") == "votacion":
            detalles = " | ".join([f"{k}: {v}" for k, v in resultado.get("detalles", {}).items()])
            resumen.append(f"   Votación: {detalles}")
        self.log_signal.emit("\n".join(resumen))

    def _procesar_audio(self, audio):
        if audio is None:
            return
        if not self.modelo.entrenado and not self.modelo.cargar():
            self._mostrar_error("No hay modelo entrenado disponible.")
            return
        nombre, conf, rms = core.predecir_locutor(self.modelo, audio)
        QtCore.QMetaObject.invokeMethod(
            self,
            "_update_detalles_audio",
            QtCore.Qt.QueuedConnection,
            QtCore.Q_ARG(str, nombre),
            QtCore.Q_ARG(float, conf),
            QtCore.Q_ARG(float, rms),
        )

    # ------------------------------------------------------------------
    # Gestión de dispositivos y cierre
    # ------------------------------------------------------------------
    def _refresh_loopbacks(self):
        self.combo_loopback.clear()
        dispositivos = audio_io.listar_parlantes_sistema()
        for disp in dispositivos:
            self.combo_loopback.addItem(disp.name, disp)
        self.log_signal.emit(f"🔄 Dispositivos loopback: {len(dispositivos)} encontrados.")

    def closeEvent(self, event: QtGui.QCloseEvent):  # pragma: no cover - evento UI
        self._accion_detener_live()
        self._accion_detener_loopback()
        super().closeEvent(event)


def main():
    app = QtWidgets.QApplication(sys.argv)
    ventana = VoiceRecognitionApp()
    ventana.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()