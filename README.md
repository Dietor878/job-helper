# job-helper

job-helper es una ayuda personal para la búsqueda de empleo, para una sola persona y en su ordenador. Recoge ofertas de LinkedIn desde un Chrome controlado por CDP, las puntúa de forma determinista contra el perfil de la persona y le deja cada día una shortlist de hasta cinco ofertas. Se usa desde un panel local en el navegador, desde el notebook `notebooks/daily_shortlist.ipynb` o desde un menú de consola, que en Windows se abre con doble clic en `job-helper.cmd`.

Tiene dos funciones opcionales: una memoria semántica con Mem0, que no interviene en la puntuación y envía texto a la API de OpenCode, y la redacción de una carta y un CV personalizados con un modelo local servido por llama.cpp u Ollama. job-helper no candidata ni envía nada.

> **Aviso:** escribir en las cajas de LinkedIn y pulsar sus filtros puede contar como automatización que sus condiciones de uso no permiten. Quien usa job-helper asume ese riesgo. Está descrito en [docs/security.md](docs/security.md).

## Requisitos

- [uv](https://docs.astral.sh/uv/getting-started/installation/). Gestiona las dependencias y Python 3.13, fijado en `.python-version`.
- [Google Chrome](https://www.google.com/chrome/). job-helper lo abre con un perfil propio, distinto del tuyo.
- Una cuenta de LinkedIn, con la interfaz en español.
- Opcional, solo para la memoria semántica: [Docker](https://docs.docker.com/get-started/get-docker/), para Qdrant, y una clave de la API de OpenCode.
- Opcional, solo para la carta y el CV: [llama.cpp](https://github.com/ggml-org/llama.cpp) (`llama-server`) u [Ollama](https://ollama.com/download), con un modelo de instrucciones.

## Arranque

### 1. Carpeta y dependencias

Pon la carpeta del proyecto en una ruta corta y fuera de carpetas sincronizadas con la nube, como `C:\Users\<usuario>\job-helper`:

- En Windows, una ruta larga deja ficheros de `.venv` por encima de 260 caracteres e impide cargar paquetes nativos como `pydantic_core`.
- Dentro de OneDrive, iCloud o Dropbox, tu perfil, tu CV, el `.env` y la sesión de LinkedIn se copian a la nube de ese proveedor.

Instala las dependencias:

```bash
uv sync
```

En Windows, `job-helper.cmd` lo hace por ti cada vez que se abre.

### 2. Perfil y criterios

Copia las plantillas, que traen datos ficticios, y rellénalas:

```bash
cp profile.example.md profile.md
cp criteria.example.yaml criteria.yaml
```

En Windows, con PowerShell:

```powershell
Copy-Item profile.example.md profile.md
Copy-Item criteria.example.yaml criteria.yaml
```

Para la carta y el CV, copia también `cover-letter.example.md` como `cover-letter.md` y `cv.example.md` como `cv.md`, y sustituye los datos ficticios por los tuyos. Git ignora los cuatro ficheros reales.

### 3. Variables de entorno (opcional)

Solo hacen falta para la memoria, la carta y el CV o las trazas. Copia `.env.example` como `.env` y rellena las que uses:

| Variable | Para qué |
| --- | --- |
| `OPENCODE_BASE_URL`, `OPENCODE_API_KEY` | API de OpenCode para la memoria. Vacías, la memoria queda desactivada y la shortlist sale igual. |
| `OPENCODE_CHAT_MODEL` | Modelo de chat de la configuración de Mem0. Por defecto, `opencode-go/hy4-flash`. |
| `LOCAL_LLM_BASE_URL` | URL del modelo local: `http://127.0.0.1:8080/v1` con `llama-server` o `http://127.0.0.1:11434/v1` con Ollama. Solo admite esta máquina. |
| `LOCAL_LLM_MODEL` | Nombre del modelo. Necesario con Ollama, por ejemplo `qwen2.5:7b`. |
| `LOCAL_LLM_API_KEY` | Solo si `llama-server` arrancó con `--api-key`. |
| `LANGFUSE_*` | Trazas locales de los agentes de desarrollo. Sin `LANGFUSE_HOST` no se envían. |
| `GITHUB_TOKEN` | Issues y pull requests desde los agentes de desarrollo. La aplicación no lo usa. |

El notebook y el menú leen el `.env` de la raíz. Una variable del entorno del proceso gana a la del `.env`.

> **Aviso:** con OpenCode configurado, el texto de tu perfil y el título y la descripción de cada oferta evaluada salen de tu ordenador hacia esa API. El contrato de encargo está pendiente de verificar; confírmalo antes de usar datos reales.

### 4. Qdrant (opcional)

Solo para la memoria con OpenCode. Escucha en `127.0.0.1:6334`:

```bash
docker compose -f .mem0/docker-compose.yml up -d
```

### 5. Primer login y primera búsqueda

Haz doble clic en `job-helper.cmd` o, en cualquier sistema, abre el menú con:

```bash
uv run python -m job_helper
```

1. Elige **2. Iniciar sesión en LinkedIn**, solo la primera vez. Inicia sesión en la ventana de Chrome que se abre y ciérrala al terminar.
2. Elige **1. Buscar ofertas**. Puede tardar varios minutos.

Para ver las ofertas, marcar decisiones y generar la carta y el CV, elige **4. Abrir el panel en el navegador** o ábrelo directamente:

```bash
uv run python -m job_helper panel
```

El notebook ofrece lo mismo por celdas:

```bash
uv run jupyter lab
```

El uso diario completo está en [docs/USAGE.md](docs/USAGE.md).

## Cuando algo falla

| Qué ves | Qué hacer |
| --- | --- |
| Falta `profile.md` o `criteria.yaml` | Copia las plantillas (paso 2 de «Arranque»). |
| El error nombra `preferences.desired_seniority` | Añádelo a `criteria.yaml`: `junior`, `mid` o `senior`. |
| «No hay sesión de LinkedIn guardada» | Haz el primer login (paso 5 de «Arranque»). |
| «La ventana de Chrome de job-helper sigue abierta» | Cierra por completo esa ventana y repite el login. |
| «Chrome terminó antes de estar listo» | Cierra las otras ventanas con el perfil de job-helper y comprueba que el puerto 9222 está libre. |
| Señal de riesgo: CAPTCHA, actividad inusual o sesión cerrada | Resuélvela en la ventana que queda abierta, cierra Chrome, borra `data/run-block` y repite. |
| Existe `data/run-block` | Revisa LinkedIn y borra el fichero a mano: mientras exista, ninguna búsqueda arranca. |
| Error técnico al listar | Revisa que las ubicaciones de `criteria.yaml` sean del mapa. Con OpenCode, comprueba también que Qdrant responde. |
| El modelo local no responde | Arranca `llama-server` u Ollama y revisa `LOCAL_LLM_BASE_URL`. |
| El modelo escribió un email o un teléfono que no es tuyo | Escribe tus datos de contacto reales en `cover-letter.md` y `cv.md`. |
| Error al importar `pydantic_core` o aviso de ruta larga | Mueve el proyecto a una ruta corta, borra `.venv` y repite `uv sync`. |

El freno de riesgo está explicado en [docs/USAGE.md](docs/USAGE.md#freno-de-riesgo-y-log-de-ejecuciones).

## Documentación

- [docs/USAGE.md](docs/USAGE.md): uso diario, puntuación, carta y CV, freno de riesgo y uso desde scripts.
- [docs/CONSTITUTION.md](docs/CONSTITUTION.md): objetivo, alcance, principios y datos personales.
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): capas, módulos, fronteras y errores.
- [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md): reglas, flujo y comprobaciones para contribuir.
- [docs/security.md](docs/security.md): modelo de amenazas.
- [docs/dpia.md](docs/dpia.md): evaluación de impacto en protección de datos.
- [docs/ai-act.md](docs/ai-act.md): clasificación orientativa del AI Act.
- [docs/system-card.md](docs/system-card.md): ficha del sistema.
- [AGENTS.md](AGENTS.md): guía para los agentes de IA que trabajan en el repositorio.

## Desarrollo con agentes

Los agentes siguen [AGENTS.md](AGENTS.md). Sus skills vienen del paquete `venturars/delivery-workflow`, declarado en `apm.yml` y fijado en `apm.lock.yaml`; `apm install` las instala. El proyecto usa el simple mode: se trabaja en `staging` y los cambios llegan a `main` por pull request.

Las comprobaciones previas a una entrega están en [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md#comprobaciones-antes-de-pedir-revisión).

## Contribuir

El flujo de trabajo, las reglas y las comprobaciones previas a una pull request están en [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md).

## Datos locales y borrado

`data/` está ignorado por git y contiene los datos locales de la shortlist:

- `data/offer-state.sqlite`: el ID de LinkedIn, el estado de cada oferta (visto, rechazado, aplicado o pendiente) y la fecha de marcado en UTC. No guarda descripciones.
- `data/offer-snapshots/<id>.json`: el snapshot de cada oferta listada, con su descripción y sin el contacto de contratación.
- `data/applications/<id>/`: la carta (`cover-letter.md`) y el CV (`cv.md`) generados para esa oferta, con datos de tu perfil y de tu CV.
- `data/mem0-qdrant/`: los vectores de la memoria semántica, con el texto original del perfil y de cada oferta evaluada, y sus metadatos locales (ID de LinkedIn, empresa, URL y total de encaje). Qdrant escucha solo en `127.0.0.1:6334`. Mem0 no extrae hechos de esos textos. El almacenamiento de Qdrant lo fija `.mem0/docker-compose.yml` (`../data/mem0-qdrant`); solo la carpeta de Mem0 deriva de `data_dir`.
- `data/mem0_history.db`: el historial de Mem0, con los mismos textos y metadatos.
- `data/mem0/`: la configuración de Mem0. `MEM0_DIR` la fija a esta carpeta, y no a `~/.mem0/`.
- `data/runs.jsonl` y `data/run-block`: el log de ejecuciones y el fichero de bloqueo.

Sin OpenCode configurado, nada de lo anterior sobre Mem0 y Qdrant se crea y ningún texto sale de la máquina hacia una API de IA. Con OpenCode, la API recibe el texto del perfil, el título y la descripción de cada oferta evaluada, para los embeddings. El chat no recibe ese texto al guardar, porque Mem0 se llama sin inferencia. El ID, la empresa, la URL y el total de encaje no se envían: se guardan como metadatos locales. El contacto de contratación (`hiring_contact`) no sale de la máquina: no entra en ningún texto enviado, en la memoria, en el estado, en los snapshots, en los errores ni en los logs. La carta y el CV usan un modelo local: el perfil, las plantillas y la oferta van solo a `llama-server` en esta máquina. La telemetría de Mem0 está desactivada en el código.

Plazos: cada oferta guardada lleva en sus metadatos locales `saved_at`, la fecha de guardado en UTC. Cuando la oferta cumple 30 días, queda bloqueada: su texto original y sus metadatos siguen en Qdrant y en el historial de Mem0, sin tratamiento ordinario ni acceso desde el flujo normal, solo a efectos de conservación. El bloqueo dura 5 años desde que la oferta cumple 30 días. Cumplido ese plazo, el borrado manual suprime el vector y las filas del historial de la oferta. El plazo de 5 años es una decisión de la persona como criterio general de prescripción de acciones personales; no es un dato del repositorio. El perfil en la memoria se reemplaza en cada ejecución. El estado de las ofertas, los snapshots, la carta y el CV generados, el log y el fichero de bloqueo se conservan hasta que la persona los borra a mano. No hay borrado automático.

El borrado de ofertas antiguas es una llamada que hace la persona; la shortlist no borra nada. Con el mismo patrón que la shortlist:

```python
from pathlib import Path

from job_helper.application.purge_old_offers import PurgeOldOffersCommand
from job_helper.bootstrap import build_purge_old_offers_service
from job_helper.infrastructure.ai.semantic_memory import AiSettings

purge = build_purge_old_offers_service(
    data_dir=Path("data"),
    ai=AiSettings.from_env(),
)
result = purge(PurgeOldOffersCommand())
print(result.removed)
```

`removed` es el número de ofertas suprimidas. Con `ai=None` no hay memoria y `removed` es 0. Las bloqueadas, las recientes, el perfil y las ofertas sin `saved_at` no cuentan ni se tocan. Las ofertas guardadas antes de esta versión no tienen `saved_at`, así que esta función no las suprime.

Para borrar la memoria entera a mano:

```bash
docker compose -f .mem0/docker-compose.yml down
rm -rf data/mem0-qdrant data/mem0_history.db data/mem0
```

`down` detiene Qdrant y no borra datos: los datos quedan en `data/mem0-qdrant` hasta que los borras con `rm`. Para que la shortlist vuelva a puntuar las ofertas ya vistas, borra también `data/offer-state.sqlite`.

Trazas de Langfuse: opcionales. Sin `LANGFUSE_HOST` en el `.env` no se envían trazas. Si las activas con `setup-langfuse`, las trazas locales se conservan 30 días y el borrado inmediato es `setup-langfuse reset --drop-data`.

## Aviso a equipos de contratación

El detalle de una oferta de LinkedIn puede nombrar a las personas de su equipo de contratación. job-helper lee esos nombres y cargos al extraer el detalle de la oferta. Aviso conforme al artículo 14 del RGPD, publicado aquí por ser la información individual desproporcionada (art. 14.5.b RGPD):

- **Responsable:** la persona que configura y ejecuta job-helper en su propio ordenador. No hay organización detrás. El texto del perfil, el título y la descripción de cada oferta se envían a la API de OpenCode, que los trata por cuenta de la persona como encargada del tratamiento; el contrato de encargo está pendiente de verificar.
- **Finalidad:** saber quién contrata antes de decidir si la persona busca o contacta ese perfil, en su propia búsqueda de empleo.
- **Datos tratados:** nombre y cargo tal como aparecen en la sección pública «Conoce al equipo de contratación» de la oferta. La fuente es la oferta pública de LinkedIn; los datos no se obtienen del interesado.
- **Base jurídica:** interés legítimo de la persona usuaria (art. 6.1.f RGPD), con el test de tres partes documentado en `docs/dpia.md`.
- **Conservación:** el contacto de contratación solo vive en memoria durante la ejecución. No se escribe en disco, no sale de la máquina y no entra en la memoria semántica ni en el estado. El título y la descripción de la oferta, que pueden mencionar al equipo, sí se envían a la API de OpenCode; el ID, la empresa, la URL y el total se guardan como metadatos locales. Todo ello se guarda en Qdrant y en el historial local: a los 30 días se bloquea y, 5 años después, se suprime con el borrado manual según «Datos locales y borrado».
- **Derechos:** acceso, rectificación, supresión, limitación, portabilidad y oposición. Se ejercen hablando directamente con la persona responsable del proyecto, que atiende la petición sin tratamiento adicional.
- **Más información:** `docs/dpia.md` y `docs/CONSTITUTION.md`, sección «Datos personales».

Si una versión futura persiste `hiring_contact`, esta exención decaerá y el aviso deberá reevaluarse antes de ese cambio.
