# System card

Fecha: 2026-12-01 · Revisión: 2026-12-15.

## Descripción del sistema

Herramienta local en Python que se conecta por CDP a un Chrome dedicado, que abre el propio listado o la persona con el script `open_chrome`, recoge ofertas de LinkedIn, aplica filtros deterministas y puntúa cada oferta con seis subpuntuaciones, sin modelos. Genera una lista diaria de hasta cinco ofertas y guarda una memoria semántica con Mem0, que usa la API de OpenCode para los embeddings; Mem0 se llama sin inferencia. Se lista desde un notebook de Jupyter local, desde el menú de consola o desde un script que usa la composición de `job_helper.bootstrap`. Desde el notebook, la persona marca su decisión sobre cada oferta y, opcionalmente, genera una carta de presentación y un CV personalizado con un modelo local servido por llama.cpp u Ollama; la persona los revisa y el código no los envía. Se ejecuta en el ordenador de la persona; Langfuse y el Qdrant de la memoria corren en local.

No hay despliegue multiusuario ni servicio remoto: el sistema se ejecuta solo en el ordenador de la persona que lo configura (`docs/CONSTITUTION.md`, «Alcance»).

## Uso previsto y fuera de uso

- **Uso previsto:** recoger, filtrar y puntuar ofertas de LinkedIn para una persona, con una lista diaria de hasta cinco. La recolección escribe la consulta en la caja de búsqueda y la ubicación en la caja del filtro de ubicación, y hace clic en los filtros de ubicación, fecha y nivel de experiencia.
- **Usuarios:** una sola persona, la que configura el proyecto. No hay política de uso compartido: compartir la herramienta o sus datos locales queda fuera del alcance declarado.
- **Fuera de uso:** automatizar el login, hacer clic en resultados de LinkedIn o escribir en cualquier campo distinto de la caja de búsqueda y la caja de ubicación del filtro, tomar decisiones sobre personas, usar el perfil real de Chrome, usar datos reales con la API de OpenCode antes de verificar el contrato de encargo.

## Modelos y datos

Modelos: los embeddings de la memoria usan la API de OpenCode y son `text-embedding-3-small`. `OPENCODE_CHAT_MODEL` sigue como variable de configuración, con `opencode-go/hy4-flash` por defecto; la memoria se llama sin inferencia. La puntuación no usa modelos. El modelo local de Ollama que estaba previsto no se integró. La carta y el CV usan el modelo que la persona sirva con `llama-server` u Ollama (`LOCAL_LLM_MODEL`), solo en esta máquina; job-helper no fija ni distribuye ese modelo.

Datos: ofertas públicas de LinkedIn; el perfil local de la persona (`profile.md`, ignorado); el título y la descripción de cada oferta evaluada, que se envían a la API de OpenCode; el ID, la empresa, la URL y el total, como metadatos locales. El detalle de qué se guarda, dónde y durante cuánto tiempo está en el README, sección «Datos locales y borrado», y en `docs/dpia.md`. Langfuse v4.90.0 guarda trazas locales con retención de 30 días. No hay model-card ni data-card: no hay modelo propio ni dataset de entrenamiento.

El contacto de contratación de las ofertas incluye datos personales de terceros; el tratamiento y el aviso están en `docs/dpia.md` y en el README.

Los textos generados pueden contener datos inexactos: el prompt pide no inventar y la persona revisa cada documento antes de usarlo.

Cambiar `OPENCODE_CHAT_MODEL`, el encargado de la API o el uso del modelo local obliga a revisar esta ficha junto con `docs/ai-act.md`, `docs/dpia.md` y `docs/security.md`.

## Evaluación

Suite de pytest, ruff, import-linter y comprobación manual opcional del primer login. Las pruebas de la shortlist usan dobles y datos ficticios: no llaman a la API de OpenCode, a Qdrant real ni a LinkedIn. El registro local de trazas con Langfuse (30 días) sirve para revisar el comportamiento, no como prueba de conformidad.

No hay métricas de calidad de la selección de ofertas: la evaluación actual es la suite de tests y la revisión manual de los resultados por la persona.

## Limitaciones y riesgos

Los selectores de LinkedIn pueden cambiar; la cookie puede caducar; la detección de sesión es solo por cookie. La puntuación suma las señales de confianza tal como se configuran: `recruitment_agency_or_consultancy` y `repost` suman confianza aunque pueden indicar lo contrario. Esa regla se revisa con datos reales. Cambiar los pesos o las reglas de la rúbrica cambia la lista.

La revisión humana de las primeras ejecuciones está pendiente de realizar: el primer login es manual por diseño y la persona revisa las primeras recogidas antes de confiar en los filtros.

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.

Fuente: `pyproject.toml`, `.gitignore`, `.env.example`, `.langfuse/docker-compose.yml`, `src/job_helper/infrastructure/ai/semantic_memory.py`, `src/job_helper/infrastructure/ai/offer_state.py`, `src/job_helper/application/offer_state_store.py`, `src/job_helper/domain/fit_score.py`, `src/job_helper/domain/session_policy.py`, `src/job_helper/infrastructure/browser/chrome_session.py`, `tests/infrastructure/test_chrome_session.py`, `tests/infrastructure/test_semantic_memory.py`, `README.md`, entrevista (2026-12-01).
