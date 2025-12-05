import sys
import time
from pathlib import Path
from src import config, audio_io, core
from src.model import EigenVoiceModel
from src.utils import GracefulKiller 

from multiprocessing import freeze_support

TEXTO_LECTURA = """
"El veloz murciélago hindú comía feliz cardillo y kiwi. 
La cigüeña tocaba el saxofón detrás del palenque de paja.
Jovencillo emponzoñado de whisky: ¡qué figurota exhibe!"
"""

def menu():
    print("\n" + "="*40)
    print("   🎙️  SISTEMA DE RECONOCIMIENTO DE VOS  🎙️")
    print("="*40)
    print("[1] Recolectar Datos (Grabar/Importar)")
    print("[2] Entrenar Modelo (Data Driven)")
    print("[3] Testear Locutor (Archivo Audio)")
    print("[4] Testear Locutor (En Vivo - VAD)")
    print("[5] Testear Audio del Sistema (Loopback)")
    print("[6] Salir")
    return input("\nSeleccione una opción: ")

# --- VISTAS (Handlers de cada opción) ---

def vista_recolectar(killer=None):
    nombre = input("Ingrese el nombre del locutor: ").strip().lower()
    if not nombre: return

    # Antiguo
    '''print("\n--- MÉTODO DE RECOLECCIÓN ---")
    print("[A] Grabar muestras manuales (Una por una)")
    print("[B] Grabar leyendo texto (Automático)")
    print("[C] Importar archivo existente")
    metodo = input("Seleccione opción: ").upper() '''

    print("\n--- MÉTODO DE RECOLECCIÓN ---")
    print("[A] Grabar muestras manuales (Una por una)")
    print("[B] Grabar leyendo texto (Automático)")
    print("[C] Importar archivo existente")
    metodo = input("Seleccione opción: ").upper()
    metodo = input("Seleccione opción: ").strip().upper()

    if metodo not in {"A", "B", "C"}:
        print("⚠️  Opción inválida. Debe ser A, B o C.")
        return


    lista_muestras = []

    '''if metodo == 'A':
        cantidad = int(input("¿Cuántas muestras? (5-10): "))
        user_dir = core.inicializar_entorno_usuario(nombre)
        for i in range(cantidad):
            if killer and killer.kill_now: return 
            input(f"Presione ENTER para grabar #{i+1}...")
            filename = user_dir / f"sample_manual_{int(time.time())}_{i}.wav"
            audio_io.grabar_audio_live(str(filename))
        return 

    elif metodo == 'B':
        print(f"\n📖 LEA: {TEXTO_LECTURA}")
        input("Presione ENTER para comenzar...")
        if killer and killer.kill_now: return
        audio_largo = audio_io.grabar_audio_live(duracion=15)
        if audio_largo is not None:
            lista_muestras = audio_io.fragmentar_audio_largo(audio_largo)

    elif metodo == 'C':
        ruta = input("Ruta del archivo: ").strip().replace('"', '')
        lista_muestras = audio_io.cargar_y_fragmentar(ruta)

    if lista_muestras:
        n = core.guardar_muestras(nombre, lista_muestras)
        print(f"✅ Se guardaron {n} muestras nuevas para '{nombre}'.")
    else:
        if metodo != 'A': print("⚠️ No se generaron muestras válidas.")'''

    if metodo == 'A':
        cantidad = int(input("¿Cuántas muestras? (5-10): "))
        try:
            cantidad = int(input("¿Cuántas muestras? (5-10): "))
        except ValueError:
            print("⚠️  Debe ingresar un número válido de muestras.")
            return

        if cantidad < 1:
            print("⚠️  Debe grabar al menos 1 muestra.")
            return

        user_dir = core.inicializar_entorno_usuario(nombre)
        for i in range(cantidad):
            if killer and killer.kill_now: return
            if killer and killer.kill_now: return
            input(f"Presione ENTER para grabar #{i + 1}...")
            filename = user_dir / f"sample_manual_{int(time.time())}_{i}.wav"
            audio_io.grabar_audio_live(str(filename))
        return
        return

    elif metodo == 'B':
        print(f"\n📖 LEA: {TEXTO_LECTURA}")
        input("Presione ENTER para comenzar...")
        if killer and killer.kill_now: return
        audio_largo = audio_io.grabar_audio_live(duracion=15)
        if audio_largo is not None:
            lista_muestras = audio_io.fragmentar_audio_largo(audio_largo)

    elif metodo == 'C':
        ruta = input("Ruta del archivo: ").strip().replace('"', '')
        lista_muestras = audio_io.cargar_y_fragmentar(ruta)

    if lista_muestras:
        n = core.guardar_muestras(nombre, lista_muestras)
        print(f"✅ Se guardaron {n} muestras nuevas para '{nombre}'.")
    else:
        if metodo != 'A': print("⚠️ No se generaron muestras válidas.")


def vista_entrenar():
    print("\n⚙️  Iniciando proceso de entrenamiento...")
    exito, mensaje, meta = core.ejecutar_entrenamiento()
    
    if exito:
        print(f"✅ {mensaje}")
        print(f"   - Muestras procesadas: {meta['muestras_totales']}")
        print(f"   - Locutores detectados: {meta['num_locutores']}")
        print(f"   - Calidad del modelo (Var): {meta['varianza_explicada']:.1%}")
    else:
        print(f"❌ {mensaje}")
        if "clases_actuales" in meta:
            print(f"   Locutores encontrados: {meta['clases_actuales']}")


def vista_test_live(modelo, killer=None):
    """
    Modo de escucha activa.
    Recibe 'killer' para poder salir del bucle infinito limpiamente.
    """
    if not modelo.entrenado and not modelo.cargar():
        return

    print("\n🔴 MODO ESCUCHA ACTIVA (Ctrl + C para salir) 🔴")
    try:
        duracion_input = input(f"Velocidad de refresco en segundos (Default {config.DURACION_GRABACION}s, Min 0.5s): ").strip()
        duracion_chunk = float(duracion_input) if duracion_input else config.DURACION_GRABACION
        if duracion_chunk < 0.5: duracion_chunk = 0.5 
    except ValueError:
        duracion_chunk = config.DURACION_GRABACION

    print(f"⚡ Velocidad: {duracion_chunk}s | Silencio: {config.UMBRAL_SILENCIO} | Confianza: {config.UMBRAL_CONFIANZA}")
    print("-" * 50)
    
    # BUCLE PRINCIPAL DE ESCUCHA
    # Ahora verificamos explícitamente si se solicitó el cierre
    while True:
        if killer and killer.kill_now:
            break
        try:
            audio = audio_io.grabar_trama(duracion_chunk)
            procesar_y_mostrar_trama(modelo, audio, killer)
        except Exception as e:
             print(f"\nError en bucle: {e}")
             break

def vista_test_system(modelo, killer=None):
    if not modelo.entrenado and not modelo.cargar():
        return

    print("\n🎧 MODO MONITOR DEL SISTEMA (Loopback) 🎧")
    print("Buscando parlantes/salidas de audio...")
    
    # Usamos la función actualizada de audio_io (ya no usa soundcard)
    mics = audio_io.listar_parlantes_sistema()
    
    if not mics:
        print("❌ No se encontraron dispositivos de Loopback.")
        print("   Asegúrese de tener parlantes habilitados y un sistema compatible (WASAPI/Windows).")
        return

    print("-" * 60)
    print(f"{ 'ID':<4} {'NOMBRE DEL DISPOSITIVO':<50}")
    print("-" * 60)
    for idx, mic in enumerate(mics):
        # 'mic' es ahora un objeto LoopbackDevice con atributo .name
        print(f"{idx:<4} {mic.name[:48]:<50}")
    print("-" * 60)

    try:
        sel = int(input("\nSeleccione el ID de la lista (0, 1, ...): "))
        selected_mic = mics[sel]
    except (ValueError, IndexError):
        print("Selección inválida.")
        return

    print(f"\n🚀 Escuchando: {selected_mic.name} (Ctrl + C para salir)...")
    
    # Usamos el generador para mantener el stream abierto
    generador = audio_io.generador_trama_sistema(config.DURACION_GRABACION, selected_mic)
    
    try:
        for audio in generador:
            if killer and killer.kill_now: break
            procesar_y_mostrar_trama(modelo, audio, killer)
    except Exception as e:
         print(f"\nInterrupción o error en monitor: {e}")

def procesar_y_mostrar_trama(modelo, audio, killer):
    """Helper para no repetir código de visualización entre Live y System"""
    if killer and killer.kill_now: return

    if audio is None:
        # Audio vacío o silenciado por VAD
        return

    nombre, conf, rms = core.predecir_locutor(modelo, audio)
    clean_padding = " " * 20 

    if rms < config.UMBRAL_SILENCIO:
        print(f"\r💤 Escuchando... (Nivel: {rms:.4f}){clean_padding}", end="", flush=True)
    else:
        bar_len = 20
        if nombre == "desconocido":
            bar = '?' * bar_len
            tag = "❓ DESCONOCIDO"
        else:
            filled = int(round(bar_len * conf))
            bar = '█' * filled + '░' * (bar_len - filled)
            tag = f"🗣️  {nombre.upper()}"
        
        print(f"\r{tag:<18} [{bar}] {conf:.1%} (Vol: {rms:.3f}){clean_padding}", end="", flush=True)


def vista_test_file(modelo):
    if not modelo.entrenado and not modelo.cargar():
        return

    ruta = input("Ruta del archivo (WAV/MP3/M4A): ").strip().replace('"', '')
    if not Path(ruta).exists():
        print("❌ Archivo no encontrado.")
        return

    print("⏳ Analizando audio...")
    resultado = core.analizar_archivo_por_votacion(modelo, ruta)
    
    if not resultado:
        print("❌ No se pudo procesar el archivo o no contenía voz suficiente.")
        return

    print("\n" + "="*40)
    print(f"🔮 RESULTADO FINAL: {resultado['ganador'].upper()}")
    print("="*40)
    print(f"📊 Confianza Global: {resultado['confianza']:.1%}")
    print(f"⏱️  Duración: {resultado['duracion']:.2f} seg")
    
    if resultado['modo'] == 'votacion':
        print("\n🗳️  Detalle de Votación (Fragmentos):")
        for locutor, votos in resultado['detalles'].items():
            if resultado['total_fragmentos'] > 0:
                pct = votos / resultado['total_fragmentos']
            else:
                pct = 0.0 
            print(f"   - {locutor.upper()}: {votos} votos ({pct:.1%})")

# --- MAIN LOOP ---

def main():
    freeze_support() 
    
    killer = GracefulKiller()
    
    modelo = EigenVoiceModel()
    modelo.cargar() 

    while not killer.kill_now:
        try:
            op = menu()
            # Verificar bandera inmediatamente después del input (por si Ctrl+C ocurrió ahí) 
            if killer.kill_now: break 
            
            if op == '1': vista_recolectar(killer)
            elif op == '2': vista_entrenar()
            elif op == '3': vista_test_file(modelo)
            elif op == '4': vista_test_live(modelo, killer)
            elif op == '5': vista_test_system(modelo, killer)
            elif op == '6': sys.exit()
        except KeyboardInterrupt:
            print("\nRegresando al menú...")
            continue
            
    print("\n👋 Programa finalizado correctamente.")

if __name__ == "__main__":
    main()
