# Arquitectura

Estas rutas son la única referencia para ubicar archivos. Objetivo, alcance y principios: [docs/CONSTITUTION.md](CONSTITUTION.md).

job-helper es un paquete Python (`src/job_helper/`) gestionado con uv. Tiene un solo módulo, `job_helper`, y se organiza solo por capa.

## Capas y rutas

| Capa | Ruta | Qué va aquí |
| --- | --- | --- |
| Presentación | `notebooks/` | Celdas delgadas: validan la entrada, llaman a un caso de uso a través de `job_helper.bootstrap` y muestran el resultado o un mensaje sin detalles internos. No importan dominio ni infraestructura. |
| Aplicación | `src/job_helper/application/` | Casos de uso, un caso por archivo, y puertos, un puerto por archivo. |
| Dominio | `src/job_helper/domain/` | Modelos y reglas puras. No hacen entrada ni salida. |
| Infraestructura | `src/job_helper/infrastructure/` | Adaptadores de cada tecnología, en tres subpaquetes: `browser/` (Playwright), `ai/` (LangChain, LangGraph, Mem0, la API de OpenCode y el modelo local de llama.cpp u Ollama) y `storage/` (PyYAML, el `.env`, las plantillas de la raíz y ficheros en `data/`). |
| Shared | `src/job_helper/shared/` | Catálogo y fábrica de errores de dominio en `errors.py`. La raíz del proyecto, `PROJECT_ROOT`, en `project_paths.py`. No importa las otras capas. |
| Composición | `src/job_helper/bootstrap/` | Único sitio donde se crean las dependencias concretas. Las raíces `build_*_service` reciben la configuración por parámetro y no leen `.env` ni el entorno. Las entradas del notebook (`list_daily_shortlist`, `generate_cover_letter` y `generate_personalized_cv`) leen el `.env` de la raíz y el entorno con `bootstrap/environment.py` y pasan la configuración ya construida. El menú de consola está en `bootstrap/cli.py`; lo abre `python -m job_helper` (`src/job_helper/__main__.py`), que en Windows lanza `job-helper.cmd`. El panel local está en `bootstrap/panel.py` (datos y trabajos), `bootstrap/panel_server.py` (servidor HTTP) y `bootstrap/panel.html` (página). |
| Pruebas | `tests/` | Espejan las capas: `tests/domain/`, `tests/application/`, `tests/infrastructure/` y `tests/shared/`, más las pruebas de paquete, bootstrap y fronteras en la raíz de `tests/`. No usan red ni servicios reales. |

Fuera de las capas, en la raíz: las plantillas `profile.example.md`, `criteria.example.yaml`, `cover-letter.example.md` y `cv.example.md`, con datos ficticios (`profile.md`, `criteria.yaml`, `cover-letter.md` y `cv.md` no se versionan), y las herramientas locales (`.langfuse/`, `.mem0/`, `.docs-rag/`, `.opencode/`, `.agents/`, `apm_modules/`, `.env` y `.delivery-workflow.yml`). No son código del proyecto.

## Ubicar un archivo nuevo

1. Elige la capa por lo que hace el archivo: una regla de negocio pura va al dominio; un caso de uso o un puerto, a la aplicación; un adaptador, a su subpaquete de `infrastructure/`; el cableado, a `bootstrap`.
2. Comprueba que el import no rompe ningún contrato de la sección de fronteras.
3. Nombra el archivo en `snake_case.py`, según PEP 8.
4. Nombra los casos de uso y las funciones con el verbo y el sustantivo del negocio, como `build_daily_shortlist` o `exclude_offer`. El verbo de lectura de la configuración local es `load`: se carga, no se consulta.

## Dependencias permitidas

- Una capa puede importar de una inferior, nunca de una superior. El orden de más alta a más baja es `infrastructure`, `application`, `domain` y `shared`.
- El dominio usa la biblioteca estándar, `job_helper.domain`, `job_helper.shared` y pydantic. Sus modelos heredan `DomainModel` de `src/job_helper/domain/model.py`, con `frozen=True` y `extra="forbid"`.
- `shared` usa la biblioteca estándar y pydantic.
- `human_pacer` usa el `random` global, una excepción documentada: los tests fijan la semilla.
- Los adaptadores de Playwright se confinan en `browser/`. `linkedin_jobs.py` no importa Playwright: tipa la página como `Any` y la recibe por parámetro.

## Casos de uso

Cada caso de uso es una función fábrica (R-PAR-08). Recibe sus puertos por parámetro y devuelve la función que ejecuta el caso con su comando:

```python
def build_daily_shortlist(*, profile: ProfileSource, offers: OfferSource, ...):
    def execute(command: BuildDailyShortlistCommand) -> Shortlist: ...

    return execute
```

## Verificación de fronteras

- Herramienta: import-linter, dependencia de desarrollo, configurada en `[tool.importlinter]` de `pyproject.toml`.
- Comando: `uv run lint-imports`. Sin esa sección, el comando termina con código 1.
- Configuración: `root_package = "job_helper"` e `include_external_packages = true`.
- Contratos en `pyproject.toml`:
  1. «Capas de job_helper» (`layers`): `infrastructure`, `application`, `domain` y `shared`, de más alta a más baja.
  2. «Independencia de adaptadores de infraestructura» (`independence`): `browser`, `ai` y `storage` no se importan entre sí.
  3. «Sin LangChain ni LangGraph fuera de ai» (`forbidden`): `domain`, `application`, `browser`, `storage` y `shared`.
  4. «Sin Playwright fuera de browser» (`forbidden`): `domain`, `application`, `ai`, `storage` y `shared`.
  5. «Sin PyYAML fuera de storage» (`forbidden`): `domain`, `application`, `browser`, `ai` y `shared`.
- `job_helper.bootstrap` no figura como origen en ningún contrato.
- El notebook no es un paquete Python: import-linter no lo analiza, y sus imports se revisan a mano. Ruff sí revisa y formatea el notebook.
- No hay integración continua: las fronteras se comprueban en local.

## Errores

- Los errores se entregan como excepciones, la forma natural de Python.
- Los errores de dominio se nombran en el catálogo de `src/job_helper/shared/errors.py`. `Kind` tiene solo `VALIDATION`, `NOT_FOUND` y `CONFLICT`.
- Los errores técnicos viven en la capa que los produce, conservan la causa en `__cause__` y no incluyen la clave de la API, el texto del perfil, la descripción de una oferta, la cookie ni detalles internos. Excepción: la memoria semántica relanza sus errores con `from None`, sin causa encadenada, para que la traza no exponga la clave (RNF-02).
- Los errores de la aplicación del freno de ejecuciones, `RunBlockedError` y `RiskDetectedError`, no entran en el catálogo.
- `DailyShortlistError`, de la composición (`job_helper.bootstrap.errors`), tampoco entra en el catálogo. Lleva `message`, un texto seguro para mostrar, y es el único error que ve el notebook. Lo lanzan todas las entradas del notebook: listar, primer login, marcar decisión y generar carta o CV.
- El notebook muestra el `message` de `DailyShortlistError`: el mensaje de un error de dominio o del freno, o un texto genérico si el error es técnico. No imprime trazas ni la causa de un error técnico.

## Decisiones vigentes

- LangChain y LangGraph solo se importan en `src/job_helper/infrastructure/ai/`.
- Las fronteras se comprueban en local con `uv run lint-imports`, sin integración continua.
- El dominio usa pydantic para sus modelos, sin entrada ni salida y sin Playwright, LangChain, LangGraph ni Jupyter.
- El catálogo de errores vive en `shared`, y `shared` no importa otras capas.
- `job_helper.bootstrap` ofrece seis entradas para el notebook —`check_local_files`, `first_login`, `list_daily_shortlist`, `mark_offer`, `generate_cover_letter` y `generate_personalized_cv`— y tres raíces para scripts: `build_daily_shortlist_service`, `build_purge_old_offers_service` y `build_generate_document_service`.
- El panel usa `http.server`, sin dependencias nuevas, y las mismas entradas que el notebook. Lee las ofertas con el caso de uso `review_offers` y sus puertos de lectura `OfferArchive` y `OfferStateReader`, que no escriben. `PanelJobs` ejecuta un solo trabajo a la vez, para que dos búsquedas no compartan el Chrome dedicado.
- `list_daily_shortlist` devuelve una `ShortlistView` (`bootstrap/shortlist_view.py`): el resumen de la pasada y, por oferta, id, total, subnotas y señales en español. La consola usa la misma vista.
- `list_daily_shortlist` llama a `ensure_chrome` (`infrastructure/browser/open_chrome`), que reutiliza el Chrome dedicado si responde en el puerto o lo abre con el script, y después conecta por `infrastructure/browser/chrome_session`, que lee el puerto de `data/chrome-port`. Al terminar, `close()` corta la conexión y no termina Chrome. Ante `RiskDetectedError`, `_run_with_chrome` llama a `keep_open()` en lugar de `close()`: Chrome queda abierto en la página de riesgo hasta que la persona lo cierra. `open_chrome` no importa Playwright. `list_daily_shortlist` no lo importa directamente: `chrome_session` lo carga al importarse.
- Las rutas por defecto del navegador, el perfil `.job-helper/chrome-profile` y el fichero `data/chrome-port`, cuelgan de `PROJECT_ROOT` (`shared/project_paths.py`), calculada desde la ubicación del fichero, y no del directorio de trabajo. `open_chrome` y `chrome_session` usan las mismas rutas.
- `build_daily_shortlist_service` recibe la página ya abierta. `list_daily_shortlist` la obtiene de `chrome_session`.
- El listado guarda un snapshot por oferta recolectada en `data/offer-snapshots/<id>.json` (`infrastructure/storage/offer_snapshots`), sin el contacto de contratación. Las ofertas `pendiente` se reabren desde ese snapshot, sin volver a abrirlas en LinkedIn, y al terminar la pasada quedan en `visto`.
- La carta y el CV los genera `generate_application_document` con el puerto `TextGenerator`. Su adaptador, `infrastructure/ai/local_llm`, llama a la API compatible con OpenAI de `llama-server` u Ollama solo en `127.0.0.1`, `localhost` o `::1`, sin proxies del entorno y con la biblioteca estándar. El prompt pone la oferta primero, como contexto, y la plantilla y la tarea al final; `clean_generated_text` corta el documento si el modelo repite un encabezado del prompt. El caso de uso recibe un reloj (`today`) para la fecha de la carta y no guarda el documento si `has_invented_contact` encuentra un email o un teléfono que no estaba en el prompt (`document.text.invented_contact`). El id de la oferta se valida como número de LinkedIn antes de nombrar ficheros o carpetas.
- `build_daily_shortlist_service` y `list_daily_shortlist` importan `infrastructure/ai`, `infrastructure/storage` y `infrastructure/browser/linkedin_jobs`.
