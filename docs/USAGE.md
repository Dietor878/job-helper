# Uso

Uso diario de job-helper y detalle de cada parte. La instalación y los fallos frecuentes están en el [README](../README.md).

## Menú de consola

En Windows se abre con doble clic en `job-helper.cmd`; en cualquier sistema, con `uv run python -m job_helper`. Tiene cinco opciones:

1. **Buscar ofertas:** abre Chrome, o reutiliza el que siga abierto, busca y muestra la shortlist en la ventana.
2. **Iniciar sesión en LinkedIn:** abre Chrome con el perfil de job-helper y espera a que lo cierres.
3. **Crear acceso directo en el Escritorio:** crea `job-helper.lnk`. Solo funciona en Windows.
4. **Abrir el panel en el navegador:** ver «Panel en el navegador».
5. **Salir.**

También acepta una orden directa, sin menú: `buscar`, `login`, `acceso-directo` o `panel`. El menú no marca decisiones ni genera la carta y el CV: eso se hace en el panel o en el notebook.

## Panel en el navegador

`uv run python -m job_helper panel`, o la opción 4 del menú, sirve una página en `http://127.0.0.1:8765/` y la abre en el navegador. Si el puerto está ocupado, usa otro libre y lo muestra en la consola. La página funciona mientras esa ventana siga abierta; se cierra con Ctrl+C.

- **Buscar ofertas** e **Iniciar sesión en LinkedIn** hacen lo mismo que en el menú. Solo hay un trabajo en marcha a la vez.
- **Tu lista** muestra en tarjetas las ofertas que superan el umbral y siguen sin decidir o `pendiente`. Si ninguna lo supera, lo dice y muestra las que se quedaron a 5 puntos o menos.
- **Todas las ofertas guardadas** muestra las que tienen snapshot en `data/offer-snapshots/`, con un filtro por nota o por decisión.
- Los botones de decisión guardan `pendiente`, `aplicado` o `rechazado`, igual que `bootstrap.mark_offer`.
- Los botones de carta y CV los generan con el modelo local o muestran los ya generados. Ver «Carta y CV con IA local».

El panel puntúa las ofertas guardadas con el `profile.md` y el `criteria.yaml` actuales, sin abrir LinkedIn: la nota puede diferir de la del día del listado si has cambiado esos ficheros. A diferencia del listado, no se limita a cinco ofertas ni a la última pasada. «Leída» es la fecha de modificación del snapshot.

## Notebook de la shortlist diaria

El notebook `notebooks/daily_shortlist.ipynb` es la forma normal de listar las cinco ofertas. Desde la raíz del proyecto, arranca Jupyter:

```bash
uv run jupyter lab
```

Abre `notebooks/daily_shortlist.ipynb` y ejecuta las celdas en orden. Todas usan solo `job_helper.bootstrap`. El notebook tiene seis pasos:

1. **Comprobar ficheros.** `bootstrap.check_local_files()` comprueba que existen `profile.md` y `criteria.yaml` en la raíz; si falta alguno, lo nombra y dice qué plantilla copiar. Si reinicias el kernel, vuelve a ejecutar esta celda.
2. **Primer login**, solo si no hay sesión guardada. `bootstrap.first_login()` abre Chrome con el perfil dedicado `.job-helper/chrome-profile/` y no termina hasta que cierres el navegador. Inicia sesión en LinkedIn en esa ventana y cierra Chrome. El código no teclea credenciales.
3. **Listar.** `bootstrap.list_daily_shortlist()`, sin argumentos, lee el `.env` de la raíz y el entorno, valida la configuración opcional de OpenCode, abre el Chrome dedicado si no responde en su puerto y se conecta a él en un hilo propio —Jupyter tiene un loop de asyncio donde la API síncrona de Playwright no arranca—. Al terminar corta la conexión, también si falla; la conexión no termina Chrome. Si LinkedIn pide verificación, detecta actividad inusual o cierra la sesión, Chrome queda abierto en la página de riesgo (ver «Freno de riesgo y log de ejecuciones»). Puede tardar varios minutos. Devuelve una `ShortlistView` con `items`, `summary` y `message`, e imprime «Listado terminado».
4. **Ver el resultado.** Para cada oferta: título, empresa, `Id` de LinkedIn, ubicación, URL, total, subnotas (`stack`, `seniority`, `modalidad y ubicación`, `salario`, `confianza` y `tamaño`) y señales de confianza en español. Encima, el resumen de la pasada: búsquedas, fichas abiertas, ofertas nuevas, pendientes reabiertas, ofertas en la shortlist y umbral. Sin ofertas sobre el umbral, la celda lo dice.
5. **Marcar decisión.** Rellena el diccionario `decisions` con el `Id` de cada oferta y `rechazado`, `aplicado` o `pendiente`, y ejecuta la celda: llama a `bootstrap.mark_offer(id, decisión)`. Con `decisions` vacío no se guarda nada. Ver «Shortlist diaria» para qué hace cada estado.
6. **Carta y CV (IA local)**, opcional. Con `generate_documents = True` y un `offer_id`, llama a `bootstrap.generate_cover_letter` y `bootstrap.generate_personalized_cv`. Ver «Carta y CV con IA local».

El notebook no exporta la shortlist ni abre fichas en Chrome, y no candidata ni rellena formularios.

Los errores conocidos se muestran con su mensaje; los técnicos, con un texto genérico y sin trazas. La sección final «Solución de problemas» recoge el kernel reiniciado, los ficheros ausentes, la sesión de LinkedIn, el Chrome dedicado abierto o que no arranca, `data/run-block`, las señales de riesgo, el campo obligatorio `preferences.desired_seniority`, el error técnico, el modelo local y la ruta larga en Windows.

El notebook se guarda sin salidas, para que los títulos, las empresas y las URLs de las ofertas no entren en git. Ruff lo revisa y lo formatea; import-linter no lo analiza.

La prueba de sesión cerrada puede dejar `data/run-block`. Mientras ese fichero exista, ninguna ejecución arranca. Para quitarlo, bórralo a mano, como se describe en «Freno de riesgo y log de ejecuciones».

## Shortlist diaria

`build_daily_shortlist`, en `job_helper.application.build_daily_shortlist`, lee el perfil y los criterios, recolecta ofertas, guarda un snapshot de cada una, reabre las `pendiente`, puntúa todas y devuelve como máximo cinco, con el resumen de la pasada (`PassSummary`). Solo entran las ofertas con total igual o superior a `limits.fit_threshold`, ordenadas de mayor a menor total. Cada oferta muestra sus seis subpuntuaciones, su total y sus señales de confianza.

La puntuación es determinista: no usa modelos ni azar. Seis subpuntuaciones de 0 a 100, con los pesos de `rubric` de `criteria.yaml`, forman el total: encaje del stack, nivel de seniority, modalidad y ubicación, salario, señales de confianza de la empresa y tamaño de empresa. Las exclusiones de `exclude_offer` son el único filtro duro; las señales y el tamaño pesan en el total, pero no excluyen una oferta.

`exclusions.max_experience_years` descarta las ofertas cuya descripción exige más años de experiencia que ese número, aunque el título no diga «senior». `required_experience_years`, en `job_helper.domain.experience`, lee las menciones ligadas a la experiencia: «5 años de experiencia», «experiencia mínima de 3 años», «al menos 4 años», «3+ años» o «at least 5 years». Un rango cuenta por su mínimo y, si hay varias menciones, cuenta la más alta. Ante la duda no descarta: «contrato de 2 años», una cifra mayor de 10 o una mención precedida de «empresa», «somos» o «trayectoria» no cuentan. Sin la clave no se filtra por años.

Cada ejecución marca como `visto` cada oferta que devuelve la recolección, pase o no el umbral. Las ofertas ya conocidas, en cualquier estado, no se vuelven a abrir en LinkedIn. La persona marca su decisión desde el paso 5 del notebook con `bootstrap.mark_offer`:

- `rechazado`: descartada; no vuelve a salir.
- `aplicado`: ya has aplicado; no vuelve a salir.
- `pendiente`: guardada para el próximo listado. Ese listado la reabre desde su snapshot (no la vuelve a abrir en LinkedIn), la puntúa otra vez con el perfil y los criterios actuales y la deja competir por la shortlist. Al terminar, pasa a `visto`. Si relistas el mismo día, también pasa a `visto`: márcala otra vez `pendiente` si quieres guardarla de nuevo. Una `pendiente` sin snapshot no se puede reabrir y sigue `pendiente`.

El id debe ser el número de LinkedIn (solo cifras) y la decisión, uno de esos tres valores; si no, no se guarda nada.

El snapshot es `data/offer-snapshots/<id>.json`: la oferta tal como la leyó el último listado (título, empresa, ubicación, modalidad, salario, nivel, contrato, sector, descripción, señales y tamaño de empresa), sin el contacto de contratación. Sirve para reabrir las `pendiente` y para generar la carta y el CV.

Para scripts, el punto de entrada es `build_daily_shortlist_service`, en `job_helper.bootstrap`. Recibe la página de Chrome ya abierta, las rutas y los ajustes de la API. No lee `.env` ni el entorno. Quien llama abre y cierra la sesión. El notebook no usa esta función: usa `list_daily_shortlist`, que abre Chrome si hace falta, corta la conexión al terminar y lee el `.env` y el entorno (o el `environ` que reciba).

Ejemplo para scripts. Antes, abre Chrome con el script `open_chrome`, como se describe en «Chrome y sesión de LinkedIn»:

```python
from pathlib import Path

from job_helper.application.build_daily_shortlist import BuildDailyShortlistCommand
from job_helper.bootstrap import build_daily_shortlist_service
from job_helper.infrastructure.ai.semantic_memory import AiSettings
from job_helper.infrastructure.browser.chrome_session import ChromeSession

session = ChromeSession()
try:
    session.connect()
    daily = build_daily_shortlist_service(
        page=session.new_page(),
        profile_path=Path("profile.md"),
        criteria_path=Path("criteria.yaml"),
        data_dir=Path("data"),
        ai=AiSettings.from_env(),
    )
    shortlist = daily(BuildDailyShortlistCommand())
finally:
    session.close()
```

`AiSettings.from_env()` lee `OPENCODE_BASE_URL`, `OPENCODE_API_KEY` y `OPENCODE_CHAT_MODEL`. Si `OPENCODE_CHAT_MODEL` no se define, vale `opencode-go/hy4-flash`. Sin OpenCode, pasa `ai=None`: la memoria queda desactivada y la shortlist sale igual. `AiSettings.from_env_optional()` devuelve `None` cuando no hay ni `OPENCODE_BASE_URL` ni `OPENCODE_API_KEY`; es lo que usa el notebook.

## Carta y CV con IA local

El paso 6 del notebook genera, para una oferta de la shortlist, una carta de presentación y un CV personalizado en Markdown. Los redacta un modelo local servido por llama.cpp (`llama-server`) u Ollama; job-helper no candidata ni envía nada. Revisa siempre el texto antes de usarlo.

Requisitos:

1. Un servidor local en marcha con un modelo de instrucciones: `llama-server` de llama.cpp (por ejemplo, `llama-server -m modelo.gguf --port 8080`) u Ollama (`ollama pull <modelo>`; Ollama sirve en el puerto 11434).
2. En el `.env` de la raíz, `LOCAL_LLM_BASE_URL` con la URL de su API compatible con OpenAI, por ejemplo `http://127.0.0.1:8080/v1` con `llama-server` o `http://127.0.0.1:11434/v1` con Ollama. Debe apuntar a esta máquina (`127.0.0.1`, `localhost` o `::1`): con otra dirección, la generación falla antes de enviar nada. `LOCAL_LLM_MODEL` es opcional con `llama-server` (por defecto `local`); con Ollama es el nombre del modelo, por ejemplo `qwen2.5:7b`. `LOCAL_LLM_API_KEY` solo hace falta si `llama-server` arrancó con `--api-key`.
3. `cover-letter.md` y `cv.md` en la raíz, copiados de `cover-letter.example.md` y `cv.example.md` y ajustados. La carta sigue la estructura y el tono de `cover-letter.md`; el CV parte de `cv.md` y conserva tus datos, empresas, puestos y fechas. Los comentarios HTML (`<!-- ... -->`) de las plantillas son notas para ti y no llegan al modelo.
4. El snapshot de la oferta en `data/offer-snapshots/`, que deja el listado (paso 3). Las ofertas listadas antes de esta versión no tienen snapshot.

`generate_cover_letter(offer_id)` y `generate_personalized_cv(offer_id)` mandan al modelo el perfil (`profile.md`), la plantilla y los datos de la oferta, nunca el contacto de contratación, y escriben `data/applications/<id>/cover-letter.md` y `data/applications/<id>/cv.md`. Una nueva generación reemplaza el fichero anterior. El prompt pide no inventar experiencia, empresas, fechas, cifras ni tecnologías y tratar el texto de la oferta como dato. La petición no pasa por proxies del entorno y espera hasta 10 minutos.

El resultado depende del modelo. Los modelos pequeños (unos 3B parámetros) redactan una carta aceptable, pero en el CV tienden a copiar secciones del perfil o del propio prompt; con 7B o más el CV sale más fiel al CV base. Si el modelo repite un encabezado del prompt (`## CV base`, `## Tarea`…), el documento se corta ahí. El prompt lleva la fecha del día. Si el documento trae un email o un teléfono que no estaba en el perfil, la plantilla ni la oferta, no se guarda y la celda lo dice: pasa sobre todo cuando la plantilla tiene huecos de contacto sin rellenar, porque el modelo los inventa. Escribe tus datos reales en `cover-letter.md` y `cv.md`. Ollama trabaja por defecto con 4096 tokens de contexto: con ofertas largas y un CV extenso, súbelo con la variable de entorno `OLLAMA_CONTEXT_LENGTH` (por ejemplo, `8192`) antes de arrancar Ollama, porque si no recorta el prompt sin avisar.

Para scripts, `build_generate_document_service`, en `job_helper.bootstrap`, recibe las rutas y un `LocalLlmSettings` ya construido, y no lee `.env` ni el entorno.

## Perfil y criterios

Los ficheros reales `profile.md` y `criteria.yaml` no se suben: `.gitignore` los deja fuera. El repositorio solo guarda las plantillas `profile.example.md` y `criteria.example.yaml`.

`load_criteria`, en `job_helper.infrastructure.storage.criteria`, lee `criteria.yaml` y devuelve `Criteria`. La ruta por defecto es `criteria.yaml` en el directorio de trabajo. `preferences.desired_seniority` es obligatorio: `junior`, `mid` o `senior`. Un `criteria.yaml` sin ese campo no carga, y el error de `CriteriaLoadError` nombra el campo. `accepted_languages` es una clave de primer nivel. Quien ya tiene un `criteria.yaml` local añade `accepted_languages` y `preferences.desired_seniority` para que el cargador lo acepte.

`FileProfileSource`, en `job_helper.infrastructure.storage.profile`, lee `profile.md` en UTF-8. Un fichero ausente, ilegible o vacío lanza `ProfileLoadError`, con la ruta y la causa.

## Chrome y sesión de LinkedIn

El listado del notebook y el menú abren Chrome por su cuenta con `ensure_chrome`: si el Chrome dedicado ya responde en el puerto, lo reutilizan; si no, lo abren con el script `open_chrome`. También puedes abrirlo a mano con ese script, en `job_helper.infrastructure.browser.open_chrome`. Desde la raíz del proyecto, ejecuta `uv run python -m job_helper.infrastructure.browser.open_chrome`. Lanza Chrome con el perfil dedicado `.job-helper/chrome-profile`, `about:blank` y `--remote-debugging-port` en `127.0.0.1`, por defecto 9222; `--port N` elige otro puerto. Es la única bandera que añade: no lleva proxy, calentamiento ni banderas extra. Cuando el puerto responde como DevTools, escribe el número en `data/chrome-port`. Si Chrome no arranca o el puerto no responde, el script falla y no deja ese fichero. No termina Chrome: la ventana la cierra la persona.

`ChromeSession`, en `job_helper.infrastructure.browser.chrome_session`, no arranca Chrome. `connect()` lee el puerto de `data/chrome-port` (9222 si falta o no es válido) y conecta por CDP. No toca el perfil real de Chrome de la persona. El perfil y `data/` quedan fuera de git.

La sesión de LinkedIn se detecta por la cookie `li_at`. Si falta, el error pide usar el modo «primer login»: `first_login()` abre Chrome visible con el mismo perfil y termina cuando la persona lo cierra tras iniciar sesión a mano. La forma normal de hacerlo es la celda del paso 2 del notebook, que llama a `bootstrap.first_login()`. Si el Chrome dedicado sigue abierto (por ejemplo, el del listado), `first_login()` pide cerrarlo antes, porque otro Chrome con el mismo perfil se cerraría al momento. El código no teclea credenciales ni envía mensajes, solicitudes de conexión o candidaturas. Sí escribe en la caja de búsqueda y en la caja de ubicación del filtro, y pulsa los filtros.

Al terminar, `close()` corta la conexión CDP, suelta Playwright y borra `data/chrome-port`. No termina Chrome. El puerto de depuración escucha solo en `127.0.0.1` mientras Chrome esté abierto con el script.

## Recolección de ofertas

La recolección escribe en LinkedIn solo lo que la búsqueda necesita, y no construye URLs con `keywords` ni `geoId`. `build_search_steps`, en `job_helper.domain.search_url`, convierte cada `Search` de `Criteria` en un paso: la consulta, la ubicación y la fecha. Un `Search` da un paso y admite una sola ubicación; con varias, falla con `search.location.several_locations`. La consulta son los roles unidos con « OR » y, después, la modalidad escrita como texto («remote», «hybrid» u «on-site»). Una ubicación fuera del mapa falla con `search.location.unknown_location`.

`LinkedInJobSearch` abre la página base de búsqueda sin parámetros, escribe la consulta en la caja de búsqueda y pulsa Enter. Después elige la ubicación en el filtro: pulsa el botón de ubicación (si la caja no se abre, vuelve a pulsarlo hasta tres veces, porque LinkedIn pinta el botón antes de que responda), escribe su nombre en la caja del filtro y hace clic en la opción sugerida. El `geoId` de esa opción debe coincidir con el mapa local (Unión Europea, España, Polonia, Madrid y Madrid y alrededores); si no coincide, falla con `search.location.geo_mismatch`. La fecha y el nivel de experiencia se aplican en un solo paso por «Todos los filtros»: el radio de la fecha, una casilla por cada nivel de `experience_levels` y «Mostrar resultados»; el desplegable rápido de fecha no filtra y no se usa. Los niveles son los de la interfaz en español de LinkedIn: Nivel básico, Administrador (Associate en inglés), Sénior, Director y Ejecutivo; «Prácticas» no es un nivel, está en «Tipo de empleo». Un nivel fuera de esa lista falla con `search.experience_levels.unknown_experience_level`. LinkedIn solo pinta los niveles que tienen resultados en esa búsqueda: un nivel sin casilla se salta. Sin niveles, LinkedIn devuelve ofertas de todos los niveles. Antes de contar tarjetas, espera a que desaparezca «Actualizando tu búsqueda…» y a que el contador de resultados sea estable.

`extract_job_cards`, en `job_helper.domain.job_card`, extrae del HTML el id de LinkedIn, el título, la empresa, la ubicación y la modalidad de cada oferta; reconoce el enlace `/jobs/view/<id>` o, en la página actual, el bloque `componentkey="job-card-component-ref-<id>"`, y el texto visible, no las clases CSS de LinkedIn. La modalidad sale del paréntesis final de la ubicación («Madrid (Híbrido)»); sin él, es `unknown`.

`extract_offer_detail`, en `job_helper.domain.offer_detail`, saca el texto visible de la descripción (encabezado «Descripción», o «Acerca del empleo» en la página actual) y de la sección «Conoce al equipo de contratación»; un panel lateral (`aside`) o el pie de página (`footer`) también cierran la sección. `open_offer` espera hasta 10 s a que aparezca «Acerca de la empresa» antes de leer el detalle: si lee antes, el pie de página (con su selector de idiomas) entra en la descripción y la oferta se descarta por idioma. El extractor saca también las señales de confianza y el tamaño de empresa. El resto del texto de la página no se devuelve.

`LinkedInJobSearch`, en `job_helper.infrastructure.browser.linkedin_jobs`, satisface el puerto `OfferSource`. `collect_offers` aplica los límites duros: 3 búsquedas, 30 ofertas abiertas y 3 perfiles visitados. Una oferta excluida no se abre, y una oferta ya vista no se vuelve a abrir. No visita perfiles, no escribe en otros campos que la caja de búsqueda y la caja de ubicación del filtro, no hace clic en resultados y no inicia sesión. Los clics se limitan a los filtros de ubicación, fecha y nivel de experiencia. `RiskDetectedError` y `RunBlockedError` se propagan sin silenciarse. La recolección no persiste nada.

## Freno de riesgo y log de ejecuciones

`detect_risk`, en `job_helper.domain.risk_signal`, clasifica una página por su URL, su título y los frames visibles, y devuelve `CAPTCHA`, `UNUSUAL_ACTIVITY`, `SESSION_CLOSED` o ninguna señal. No lee el contenido HTML. Cada señal lleva el marcador que coincidió y su origen, que es `url`, `título` o `iframe`. Los frames de telemetría conocidos (`li.protechts.net`, `cs.ns1p.net`, `merchantpool1.linkedin.com` y `www.google.com/recaptcha/enterprise/anchor`) se descartan antes de cualquier otra comprobación, así que no frenan aunque su URL lleve `uc=scraping`. Un iframe frena solo si es visible y su URL tiene `/checkpoint`, `captcha` o `uc=scraping`. Las URLs de los frames no se guardan en el registro, en los errores ni en los logs. La recolección observa cada página tras la carga y otra vez tras el desplazamiento o la lectura. `RunBrake`, en `job_helper.application.run_brake`, para la ejecución con `RiskDetectedError` ante una señal, escribe el bloqueo y deja el registro. Tras una `RiskDetectedError`, `list_daily_shortlist` deja Chrome abierto en la página de riesgo: `keep_open()` suelta Playwright, pero no borra el puerto ni termina el proceso. La verificación puede ser invisible y servirse en un iframe, así que se resuelve en esa ventana; después la persona cierra Chrome, borra `data/run-block` y vuelve a ejecutar la celda. Ante cualquier otro error, la conexión se corta con `close()` y Chrome sigue abierto hasta que la persona lo cierra.

El recolector desplaza la página con la rueda del ratón, no con JavaScript inyectado, y espera `domcontentloaded` con un plazo de 20 segundos. La pausa de lectura está acotada a 25 segundos aunque el HTML sea muy largo: un HTML completo de LinkedIn podía dejar la ejecución dormida durante horas.

El bloqueo es `data/run-block`, con la señal y la fecha en JSON. Mientras exista el fichero, ninguna ejecución arranca. No hay desbloqueo automático: solo el borrado manual lo quita.

El log es `data/runs.jsonl`: una línea JSON por ejecución con las fechas en UTC, las páginas visitadas con su URL saneada (sin consulta ni fragmento), los límites, la señal con su marcador y su origen (`signal_marker` y `signal_origin`), los avisos (`notices`) y el resultado. El único aviso es `zero_cards`: una búsqueda que no devuelve tarjetas lo añade cuando la página ya no muestra «Actualizando tu búsqueda…» y el contador es estable. La ejecución sigue con el resto de búsquedas. No recibe cookies, valores del `.env`, datos del perfil de Chrome ni contenido de páginas.

## Variables de entorno en scripts

Las entradas para scripts no leen el `.env`. Carga sus variables antes de ejecutar:

```bash
set -a; source .env; set +a
```

En Windows, con PowerShell:

```powershell
Get-Content .env | Where-Object { $_ -match '^\s*[^#\s][^=]*=' } | ForEach-Object { $name, $value = $_ -split '=', 2; Set-Item "env:$($name.Trim())" $value.Trim() }
```
