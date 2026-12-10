# Threat model

Fecha: 2026-12-01 · Revisión: 2026-12-09.

## Activos

| Activo | Dónde está | Por qué importa |
| --- | --- | --- |
| Cookie de sesión li_at | Perfil .job-helper/ (ignorado) | Da acceso a la cuenta de LinkedIn |
| Token de GitHub y claves Langfuse | .env (ignorado) | Permite abrir issues/PR y consultar trazas |
| Perfil y criterios reales | profile.md y criteria.yaml (ignorados) | Contienen los datos de búsqueda de la persona |
| Servicios locales | Langfuse, opcional, en 127.0.0.1 | Procesa trazas |
| Estado de las ofertas | data/offer-state.sqlite (ignorado) | Guarda solo el ID, el estado y la fecha de marcado, sin títulos ni descripciones |
| Listas guardadas | data/shortlists/ (ignorado) | Guarda la lista de cada día con título, empresa, ubicación, URL y puntuaciones, sin descripciones ni contacto de contratación |
| Registro local de incidentes y ejecuciones | data/run-block y data/runs.jsonl (ignorados) | El fichero de bloqueo y el log de ejecuciones nombran la señal de riesgo y su fecha para que la persona revise; no contienen cookies ni secretos |

Decisión: no hay copias de seguridad de los ficheros reales (`.env`, `.job-helper/`, `data/`, `output/`, `profile.md`, `criteria.yaml` y `.langfuse/`). Solo existen en el ordenador de la persona y están ignorados por git. La pérdida de esos ficheros es aceptable por decisión de la persona responsable, porque el repositorio conserva las plantillas versionadas `profile.example.md` y `criteria.example.yaml` para recrear la configuración. Este documento no añade copias ni mecanismos de restauración.

## Actores

| Actor | Acceso | Motivación |
| --- | --- | --- |
| Persona usuaria | Local, dueña del equipo | Usar la herramienta para su búsqueda de empleo |
| Scripts del proyecto | Perfil de Chrome y ficheros locales | Recoger y filtrar ofertas |
| Langfuse local, opcional | Solo 127.0.0.1 | Registrar trazas |
| LinkedIn | Servicio externo de origen de ofertas | Fuente pública de ofertas |

No hay otros usuarios ni perfiles de acceso: el sistema es de una sola persona, en local y sin servicio remoto (`docs/CONSTITUTION.md`, «Alcance»).

## Amenazas y mitigaciones

| Id | Amenaza | Activo | Mitigación |
| --- | --- | --- | --- |
| T-01 | Inyección de instrucciones por el texto de las ofertas | Descripciones de ofertas | El texto de las ofertas no pasa por ningún modelo de lenguaje: la puntuación es determinista y ninguna acción depende de una respuesta de modelo |
| T-02 | Fuga de datos a un servicio externo | Perfil, criterios y ofertas evaluadas | job-helper no llama a ninguna API: el perfil y las ofertas solo se leen en memoria y no salen de la máquina |
| T-03 | Envenenamiento de datos | Ofertas recogidas | Recolección acotada: `LinkedInJobSearch` escribe solo en la caja de búsqueda y en la caja de ubicación del filtro, hace clic solo para elegir ubicación y fecha, no hace clic en resultados y no inicia sesión; la ubicación se valida contra el mapa de ids verificados; los filtros son deterministas; la extracción de tarjetas es una función pura del dominio; sin entrenamiento propio |
| T-04 | Robo de cookie o sesión | Perfil Chrome | Perfil dedicado ignorado por git; sin automatización de login; puerto solo en 127.0.0.1 |
| T-05 | Secretos en logs o errores | .env y Langfuse | Mensajes sin cookie ni claves; los errores técnicos salen con un texto genérico, sin su causa; .env y data/ ignorados; el log de ejecuciones tiene claves cerradas y URL sin consulta ni fragmento, y marcador y origen de la señal sin URLs de frames; `data/run-block` y `data/runs.jsonl` se escriben con modo 0600 y O_NOFOLLOW (Windows no tiene O_NOFOLLOW y la bandera no se aplica allí); telemetría enmascarada |
| T-06 | Puerto local alcanzable desde la red | CDP y Langfuse | Enlace solo a 127.0.0.1 (CDP en el puerto 9222 por defecto y Langfuse); el puerto de CDP se guarda en `data/chrome-port`, ignorado por git, y está abierto mientras Chrome corre con el script |
| T-07 | Seguir navegando tras una señal de riesgo (CAPTCHA, actividad inusual o sesión cerrada) | Cookie de sesión y cuenta de LinkedIn | Freno fail-closed: `detect_risk` clasifica la URL, el título y los frames visibles de la página, sin leer su HTML; descarta los frames de telemetría conocidos antes de comprobar su visibilidad; un frame restante cuenta como visible si no se puede comprobar (RNF-02); no guarda URLs de frames; la recolección llama a `RunBrake.observe` en cada página al cargar, tras desplazar o leer y antes de extraer; RunBrake para la ejecución y escribe data/run-block, y las ejecuciones nuevas se rechazan hasta el borrado manual del fichero; Chrome queda abierto en la página de riesgo hasta que la persona lo cierra |

La recolección no persiste el contenido de las ofertas: lee las tarjetas de búsqueda, abre el detalle de las aptas con `open_offer` y devuelve una tupla en memoria. El equipo de contratación no se escribe en disco ni entra en el log. La única huella en disco de una apertura es la URL saneada que el freno registra como visita en `data/runs.jsonl`. La shortlist tampoco guarda descripciones: de cada oferta evaluada queda su ID y su estado en `data/offer-state.sqlite`, y de las que entran en la lista del día, los campos que muestra el notebook en `data/shortlists/`.

T-01 y T-02 se revisan si se añade un modelo de lenguaje o una API externa: el riesgo cambia y hay que reevaluarlo.

## Riesgo residual

La detección de riesgo ya no mira el HTML de la página: una verificación que no aparezca en la URL, en el título ni en un frame visible con marcador de desafío no frena la ejecución. Escribir en la caja de búsqueda y en la caja de ubicación del filtro, y hacer clic en los filtros, puede contar como automatización que las condiciones de uso de LinkedIn no permiten; la persona usuaria conoce ese riesgo y lo acepta.

Queda el riesgo de que la sesión de LinkedIn expire o de que cambie el DOM de las páginas de búsqueda y de detalle: la extracción no depende de clases CSS de LinkedIn (reconoce el enlace `/jobs/view/<id>` y el texto visible; el detalle, los encabezados «Descripción» y «Conoce al equipo de contratación»), pero un cambio de DOM puede dejar la recolección sin tarjetas o el detalle sin textos; una página sin resultados no es un error y la persona debe revisar las primeras ejecuciones. Si LinkedIn cambia sus URL o títulos, los marcadores de riesgo pueden quedar desfasados; el freno es fail-closed y la persona revisa el fichero de bloqueo y el log.

La persona que configura y usa el proyecto acepta el riesgo residual. Es la usuaria y la interesada principal del tratamiento; los reclutadores mencionados en las ofertas son terceros interesados con un impacto mínimo según el criterio de `docs/dpia.md` (secciones 2 a 4).

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.

Fuente: `src/job_helper/infrastructure/browser/chrome_session.py`, `open_chrome.py`, `session_policy.py`, `risk_signal.py`, `run_brake.py`, `run_block.py`, `run_log.py`, `search_url.py`, `job_card.py`, `offer_detail.py`, `linkedin_jobs.py`, `src/job_helper/infrastructure/ai/offer_state.py`, `src/job_helper/application/build_daily_shortlist.py`, `src/job_helper/bootstrap/list_daily_shortlist.py`, `offer_state_store.py`; `.env.example`; `.langfuse/docker-compose.yml`; `README.md`; `.gitignore`; entrevista (2026-12-01).
