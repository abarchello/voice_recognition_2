# Guía para Contribuir al Proyecto de Reconocimiento de Locutor

¡Gracias por tu interés en contribuir a este proyecto! Sigue estas directrices para asegurar un proceso de colaboración fluido y mantener la consistencia del código.

## 🚀 Configuración del Entorno de Desarrollo

1.  **Clonar el Repositorio:**
    Primero, clona el repositorio a tu máquina local:
    ```bash
    git clone <URL_DEL_REPOSITORIO>
    cd voice_recognition
    ```
    *(Nota: Reemplaza `<URL_DEL_REPOSITORIO>` con la URL real de tu repositorio Git.)*

2.  **Instalar `uv`:**
    Este proyecto usa `uv` para una gestión de paquetes rápida y eficiente. Si no lo tienes instalado, puedes hacerlo así:
    *   **Windows (PowerShell):**
        ```powershell
        powershell -c "irm https://astral.sh/uv/install.ps1 | iex"
        ```
    *   **macOS/Linux:**
        ```bash
        curl -LsSf https://astral.sh/uv/install.sh | sh
        ```
    Asegúrate de que `uv` esté en tu `PATH`.

3.  **Sincronizar Dependencias:**
    Una vez en la raíz del proyecto, sincroniza las dependencias para crear el entorno virtual y descargar las librerías necesarias:
    ```bash
    uv sync
    ```

## 🛠️ Desarrollo

### Añadir Nuevas Dependencias

Si tu funcionalidad requiere una nueva librería, añádela usando `uv`:
```bash
uv add <nombre-del-paquete>
```
Esto instalará el paquete y actualizará `pyproject.toml` y `uv.lock`.

### Estilo de Código y Formato

El proyecto busca mantener un estilo de código consistente. Se recomienda el uso de `ruff` para linting y formateo.

*   **Linting (Verificación de Errores y Estilo):**
    ```bash
    uv run ruff check .
    ```
*   **Formateo Automático (Arreglo de Estilo):**
    ```bash
    uv run ruff format .
    ```
    Es buena práctica ejecutar `ruff format .` antes de cada commit para asegurar que el código cumple con el formato estándar.

### Ejecución de Tests

Actualmente, no se han implementado tests unitarios específicos. **TODO:** Añadir `pytest` y definir una estructura de tests.
*(Una vez implementados los tests, el comando para ejecutarlos será: `uv run pytest`)*

## ✅ Antes de Enviar Cambios

1.  Asegúrate de que todo el código esté en **Español** (nombres de variables, funciones, comentarios).
2.  Verifica que tu código cumple con el formato ejecutando `uv run ruff format .`.
3.  Pasa las verificaciones de `ruff` con `uv run ruff check .`.
4.  Si se han añadido tests, asegúrate de que todos pasen.
5.  Crea un mensaje de commit claro y descriptivo.

¡Tu colaboración es muy apreciada!
