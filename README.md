# job-helper

job-helper es una ayuda personal para la búsqueda de empleo. Recoge ofertas de LinkedIn desde un Chrome controlado por CDP, las puntúa de forma determinista contra el perfil de la persona y le deja cada día una shortlist de hasta cinco ofertas. No usa modelos de IA ni APIs externas: solo Chrome y LinkedIn. La forma normal de listar las ofertas es el notebook `notebooks/daily_shortlist.ipynb`, de Jupyter. El paquete Python está en `src/job_helper/`, y las capas y sus fronteras están en `docs/ARCHITECTURE.md`.

## Inicio rápido

1. Instala los requisitos:
   - uv.
   - Python 3.13, fijado en `.python-version`. `uv sync` usa un Python 3.13 gestionado por uv.
   - Chrome, abierto con el script `open_chrome` para la sesión controlada por CDP.
2. Instala las dependencias:

   ```bash
   uv sync
   ```

3. Copia las plantillas con datos ficticios y rellénalas en local. `cp` funciona igual en bash y en PowerShell:

   ```bash
   cp profile.example.md profile.md
   cp criteria.example.yaml criteria.yaml
   ```

4. Comprueba el proyecto con las cuatro verificaciones:

   ```bash
   uv run pytest
   uv run ruff check
   uv run ruff format --check
   uv run lint-imports
   ```

5. Abre el notebook de la shortlist diaria y ejecuta sus celdas en orden, como se describe en «Notebook de la shortlist diaria».

## Perfil y criterios

Los ficheros reales `profile.md` y `criteria.yaml` no se suben: `.gitignore` los deja fuera. El repositorio solo guarda las plantillas `profile.example.md` y `criteria.example.yaml`.

`load_criteria`, en `job_helper.infrastructure.storage.criteria`, lee `criteria.yaml` y devuelve `Criteria`. La ruta por defecto es `criteria.yaml` en el directorio de trabajo. `preferences.desired_seniority` es obligatorio: `junior`, `mid` o `senior`. Un `criteria.yaml` sin ese campo no carga, y el error de `CriteriaLoadError` nombra el campo. `accepted_languages` es una clave de primer nivel. Quien ya tiene un `criteria.yaml` local añade `accepted_languages` y `preferences.desired_seniority` para que el cargador lo acepte.

`FileProfileSource`, en `job_helper.infrastructure.storage.profile`, lee `profile.md` en UTF-8. Un fichero ausente, ilegible o vacío lanza `ProfileLoadError`, con la ruta y la causa.

## Chrome y sesión de LinkedIn

Chrome lo abre a mano el script `open_chrome`, en `job_helper.infrastructure.browser.open_chrome`. Desde la raíz del proyecto, ejecuta `uv run python -m job_helper.infrastructure.browser.open_chrome`. Lanza Chrome con el perfil dedicado `.job-helper/chrome-profile`, `about:blank` y `--remote-debugging-port` en `127.0.0.1`, por defecto 9222; `--port N` elige otro puerto. Es la única bandera que añade: no lleva proxy, calentamiento ni banderas extra. Cuando el puerto responde como DevTools, escribe el número en `data/chrome-port`. Si Chrome no arranca o el puerto no responde, el script falla y no deja ese fichero. No termina Chrome: la ventana la cierra la persona.

`ChromeSession`, en `job_helper.infrastructure.browser.chrome_session`, no arranca Chrome. `connect()` lee el puerto de `data/chrome-port` (9222 si falta o no es válido) y conecta por CDP. No toca el perfil real de Chrome de la persona. El perfil y `data/` quedan fuera de git.

La sesión de LinkedIn se detecta por la cookie `li_at`. Si falta, el error pide usar el modo «primer login»: `first_login()` abre Chrome visible con el mismo perfil y termina cuando la persona lo cierra tras iniciar sesión a mano. La forma normal de hacerlo es la última celda del notebook, que llama a `bootstrap.first_login()`. El código no teclea credenciales ni envía mensajes, solicitudes de conexión o candidaturas. Sí escribe en la caja de búsqueda y en la caja de ubicación del filtro, y pulsa los filtros.

Al terminar, `close()` corta la conexión CDP, suelta Playwright y borra `data/chrome-port`. No termina Chrome. El puerto de depuración escucha solo en `127.0.0.1` mientras Chrome esté abierto con el script.

## Recolección de ofertas

La recolección escribe en LinkedIn solo lo que la búsqueda necesita, y no construye URLs con `keywords` ni `geoId`. `build_search_steps`, en `job_helper.domain.search_url`, convierte cada `Search` de `Criteria` en un paso: la consulta, la ubicación y la fecha. Un `Search` da un paso y admite una sola ubicación; con varias, falla con `search.location.several_locations`. La consulta son los roles unidos con « OR » y, después, la modalidad escrita como texto («remote», «hybrid» u «on-site»). Una ubicación fuera del mapa falla con `search.location.unknown_location`.

`LinkedInJobSearch` abre la página base de búsqueda sin parámetros, escribe la consulta en la caja de búsqueda y pulsa Enter. Después elige la ubicación en el filtro: escribe su nombre en la caja del filtro y hace clic en la opción sugerida. El `geoId` de esa opción debe coincidir con el mapa local (Unión Europea, España, Polonia, Madrid y Madrid y alrededores); si no coincide, falla con `search.location.geo_mismatch`. La fecha se aplica por «Todos los filtros», el radio de la fecha y «Mostrar resultados»; el desplegable rápido de fecha no filtra y no se usa. Antes de contar tarjetas, espera a que desaparezca «Actualizando tu búsqueda…» y a que el contador de resultados sea estable.

`extract_job_cards`, en `job_helper.domain.job_card`, extrae del HTML el id de LinkedIn, el título, la empresa y la ubicación de cada oferta; reconoce el enlace y el texto visible, no las clases CSS de LinkedIn.

`extract_offer_detail`, en `job_helper.domain.offer_detail`, saca el texto visible de la descripción y de la sección «Conoce al equipo de contratación», y las señales de confianza y el tamaño de empresa. El resto del texto de la página no se devuelve.

`LinkedInJobSearch`, en `job_helper.infrastructure.browser.linkedin_jobs`, satisface el puerto `OfferSource`. `collect_offers` aplica los límites duros: 3 búsquedas, 30 ofertas abiertas y 3 perfiles visitados. Una oferta excluida no se abre, y una oferta ya vista no se vuelve a abrir. No visita perfiles, no escribe en otros campos que la caja de búsqueda y la caja de ubicación del filtro, no hace clic en resultados y no inicia sesión. Los clics se limitan a elegir la ubicación y la fecha en los filtros. `RiskDetectedError` y `RunBlockedError` se propagan sin silenciarse. La recolección no persiste nada.

## Notebook de la shortlist diaria

El notebook `notebooks/daily_shortlist.ipynb` es la forma normal de listar las cinco ofertas. Desde la raíz del proyecto, arranca Jupyter:

```bash
uv run jupyter lab
```

Abre `notebooks/daily_shortlist.ipynb` y ejecuta las celdas en orden, de arriba abajo. El notebook está dividido en seis pasos:

1. **Preparar el entorno.** La celda comprueba que existen `profile.md` y `criteria.yaml` en la raíz; si falta alguno, lo nombra.
2. **Primer login de LinkedIn**, solo si no hay sesión guardada. La celda llama a `bootstrap.first_login()`, que abre Chrome con el perfil dedicado, imprime un aviso y no termina hasta que cierres el navegador. Busca la ventana —puede estar detrás de Jupyter o en otro espacio—, ve a `linkedin.com`, inicia sesión y cierra Chrome por completo. Esa celda solo deja la cookie de sesión en el perfil: no borra la shortlist ni escribe datos.
3. **Listar las ofertas.** Antes, abre Chrome con el script `open_chrome` (ver «Chrome y sesión de LinkedIn») y no lo cierres mientras usas el listado. La celda llama a `list_daily_shortlist`, de `job_helper.bootstrap`, que se conecta al Chrome abierto en un hilo propio —Jupyter tiene un loop de asyncio donde la API síncrona de Playwright no arranca— y corta la conexión al terminar, también si falla. La conexión no termina Chrome. Si LinkedIn pide verificación, detecta actividad inusual o cierra la sesión, Chrome queda abierto en la página de riesgo hasta que la persona lo cierra (ver «Freno de riesgo y log de ejecuciones»). Puede tardar varios minutos.
4. **Ver el resultado.** La celda muestra las ofertas con sus seis subpuntuaciones, su total y sus señales de confianza, o un mensaje si ninguna supera el umbral.
5. **Listas guardadas.** La celda llama a `list_saved_daily_shortlists` y muestra las listas de los últimos siete días con lista, con la nota, el título, la empresa y el enlace de cada oferta. `DIAS` cambia cuántas; `None` las muestra todas.
6. **Seguimiento de candidaturas.** La primera celda marca una oferta con `track_offer_state`: en `OFERTA` va el enlace de LinkedIn o su ID, y en `ESTADO`, `interesa`, `aplicado`, `entrevista` o `rechazado`. La segunda llama a `list_tracked_applications` y muestra tus candidaturas, de la marcada más recientemente a la más antigua.

Los pasos 5 y 6 no abren Chrome ni LinkedIn: solo leen y escriben en `data/`.

Los errores conocidos se muestran con su mensaje; los técnicos, con un texto genérico y sin trazas. La sección final «Solución de problemas» del notebook recoge la verificación de LinkedIn, la actividad inusual, la sesión cerrada, el campo obligatorio `preferences.desired_seniority` de `criteria.yaml`, los ficheros ausentes, el error técnico, `data/run-block`, una lista guardada dañada y un enlace de oferta que no se reconoce.

El notebook se guarda sin salidas, para que los títulos, las empresas y las URLs de las ofertas no entren en git. Ruff lo revisa y lo formatea; import-linter no lo analiza.

La prueba de sesión cerrada puede dejar `data/run-block`. Mientras ese fichero exista, ninguna ejecución arranca. Para quitarlo, bórralo a mano, como se describe en «Freno de riesgo y log de ejecuciones».

## Shortlist diaria

`build_daily_shortlist`, en `job_helper.application.build_daily_shortlist`, lee el perfil y los criterios, recolecta ofertas, puntúa cada una y devuelve como máximo cinco. Solo entran las ofertas con total igual o superior a `limits.fit_threshold`, ordenadas de mayor a menor total. Cada oferta muestra sus seis subpuntuaciones, su total y sus señales de confianza.

La puntuación es determinista: no usa modelos ni azar. Seis subpuntuaciones de 0 a 100, con los pesos de `rubric` de `criteria.yaml`, forman el total: encaje del stack, nivel de seniority, modalidad y ubicación, salario, señales de confianza de la empresa y tamaño de empresa. La modalidad se lee del paréntesis final de la ubicación de la tarjeta («Madrid, España (Híbrido)»). Su mitad de la subpuntuación vale 100 si coincide con `preferences.modality`, 50 menos por cada paso de distancia en el orden remoto, híbrido, presencial, y 50 si la tarjeta no la indica. Una oferta híbrida o presencial fuera de `preferences.locations` se descarta. Las exclusiones de `exclude_offer` son el único filtro duro; las señales y el tamaño pesan en el total, pero no excluyen una oferta.

Cada ejecución marca como `visto` cada oferta que devuelve la recolección, pase o no el umbral. Una oferta con cualquier estado (`visto`, `interesa`, `aplicado`, `entrevista` o `rechazado`) no se vuelve a abrir ni entra en el resumen.

Si la lista tiene alguna oferta, la ejecución la guarda en `data/shortlists/AAAA-MM-DD.json`, con la fecha local, mediante `JsonShortlistArchive` (`job_helper.infrastructure.storage.shortlist_archive`). Dos ejecuciones del mismo día se combinan en el mismo fichero: una oferta repetida conserva su última versión y la lista queda ordenada de mayor a menor nota. El fichero guarda lo que muestra el notebook: ID, título, empresa, modalidad, ubicación, URL, señales, tamaño y las seis subpuntuaciones con el total. No guarda la descripción ni el contacto de contratación.

## Seguimiento de candidaturas

El seguimiento usa el mismo `data/offer-state.sqlite` que las marcas `visto`. `track_offer` (`job_helper.application.track_offer`) lee el ID de LinkedIn de un ID suelto o de un enlace con `/jobs/view/<id>` o `currentJobId=<id>` y escribe uno de los estados de seguimiento: `interesa`, `aplicado`, `entrevista` o `rechazado`. `visto` queda reservado a la shortlist. Gana el último estado marcado. `list_applications` (`job_helper.application.list_applications`) une los estados de seguimiento con la última lista guardada en la que aparece cada oferta, para mostrar su título, su empresa y su nota; una oferta que no está en ninguna lista guardada sale solo con su ID y su enlace.

Las entradas del notebook son `track_offer_state`, `list_tracked_applications` y `list_saved_daily_shortlists`, en `job_helper.bootstrap`. Sus errores llegan como `DailyShortlistError`, con un mensaje seguro para mostrar.

Para scripts, el punto de entrada es `build_daily_shortlist_service`, en `job_helper.bootstrap`. Recibe la página de Chrome ya abierta y las rutas. No lee `.env` ni el entorno. Quien llama abre y cierra la sesión. El notebook no usa esta función: usa `list_daily_shortlist`, que abre y cierra Chrome por su cuenta.

Ejemplo para scripts. Antes, abre Chrome con el script `open_chrome`, como se describe en «Chrome y sesión de LinkedIn»:

```python
from pathlib import Path

from job_helper.application.build_daily_shortlist import BuildDailyShortlistCommand
from job_helper.bootstrap import build_daily_shortlist_service
from job_helper.infrastructure.browser.chrome_session import ChromeSession

session = ChromeSession()
try:
    session.connect()
    daily = build_daily_shortlist_service(
        page=session.new_page(),
        profile_path=Path("profile.md"),
        criteria_path=Path("criteria.yaml"),
        data_dir=Path("data"),
    )
    shortlist = daily(BuildDailyShortlistCommand())
finally:
    session.close()
```

## Freno de riesgo y log de ejecuciones

`detect_risk`, en `job_helper.domain.risk_signal`, clasifica una página por su URL, su título y los frames visibles, y devuelve `CAPTCHA`, `UNUSUAL_ACTIVITY`, `SESSION_CLOSED` o ninguna señal. No lee el contenido HTML. Cada señal lleva el marcador que coincidió y su origen, que es `url`, `título` o `iframe`. Los frames de telemetría conocidos (`li.protechts.net`, `cs.ns1p.net`, `merchantpool1.linkedin.com` y `www.google.com/recaptcha/enterprise/anchor`) se descartan antes de cualquier otra comprobación, así que no frenan aunque su URL lleve `uc=scraping`. Un iframe frena solo si es visible y su URL tiene `/checkpoint`, `captcha` o `uc=scraping`. Las URLs de los frames no se guardan en el registro, en los errores ni en los logs. La recolección observa cada página tras la carga y otra vez tras el desplazamiento o la lectura. `RunBrake`, en `job_helper.application.run_brake`, para la ejecución con `RiskDetectedError` ante una señal, escribe el bloqueo y deja el registro. Tras una `RiskDetectedError`, `list_daily_shortlist` deja Chrome abierto en la página de riesgo: `keep_open()` suelta Playwright, pero no borra el puerto ni termina el proceso. La verificación puede ser invisible y servirse en un iframe, así que se resuelve en esa ventana; después la persona cierra Chrome, borra `data/run-block` y vuelve a ejecutar la celda. Ante cualquier otro error, la conexión se corta con `close()` y Chrome sigue abierto hasta que la persona lo cierra.

El recolector desplaza la página con la rueda del ratón, no con JavaScript inyectado, y espera `domcontentloaded` con un plazo de 20 segundos. La pausa de lectura está acotada a 25 segundos aunque el HTML sea muy largo: un HTML completo de LinkedIn podía dejar la ejecución dormida durante horas.

El bloqueo es `data/run-block`, con la señal y la fecha en JSON. Mientras exista el fichero, ninguna ejecución arranca. No hay desbloqueo automático: solo el borrado manual lo quita.

El log es `data/runs.jsonl`: una línea JSON por ejecución con las fechas en UTC, las páginas visitadas con su URL saneada (sin consulta ni fragmento), los límites, la señal con su marcador y su origen (`signal_marker` y `signal_origin`), los avisos (`notices`) y el resultado. El único aviso es `zero_cards`: una búsqueda que no devuelve tarjetas lo añade cuando la página ya no muestra «Actualizando tu búsqueda…» y el contador es estable. La ejecución sigue con el resto de búsquedas. No recibe cookies, valores del `.env`, datos del perfil de Chrome ni contenido de páginas.

## Datos locales y borrado

`data/` está ignorado por git y contiene los datos locales de la shortlist:

- `data/offer-state.sqlite`: el ID de LinkedIn, el estado de cada oferta (visto, interesa, aplicado, entrevista o rechazado) y la fecha de marcado en UTC. No guarda títulos, empresas ni descripciones.
- `data/shortlists/AAAA-MM-DD.json`: la lista de cada día con ofertas, como máximo cinco por ejecución, con ID, título, empresa, modalidad, ubicación, URL, señales, tamaño y puntuaciones. No guarda descripciones ni el contacto de contratación.
- `data/runs.jsonl` y `data/run-block`: el log de ejecuciones y el fichero de bloqueo.

Nada sale de la máquina salvo la navegación por LinkedIn: job-helper no llama a modelos de IA ni a otras APIs. El perfil, los criterios y la descripción de cada oferta solo se leen en memoria durante la ejecución. El título, la empresa y la ubicación solo se guardan para las ofertas que entran en la lista del día. El contacto de contratación (`hiring_contact`) no entra en el estado, en los errores ni en los logs.

Plazos: el estado de las ofertas, las listas guardadas, el log y el fichero de bloqueo se conservan hasta que la persona los borra a mano. No hay borrado automático. Para borrar las listas guardadas, borra `data/shortlists/` o el fichero de un día. Para que la shortlist vuelva a puntuar las ofertas ya vistas, borra `data/offer-state.sqlite`.

## Aviso a equipos de contratación

El detalle de una oferta de LinkedIn puede nombrar a las personas de su equipo de contratación. job-helper lee esos nombres y cargos al extraer el detalle de la oferta. Aviso conforme al artículo 14 del RGPD, publicado aquí por ser la información individual desproporcionada (art. 14.5.b RGPD):

- **Responsable:** la persona que configura y ejecuta job-helper en su propio ordenador. No hay organización detrás ni encargados del tratamiento: job-helper no envía datos a ninguna API.
- **Finalidad:** saber quién contrata antes de decidir si la persona busca o contacta ese perfil, en su propia búsqueda de empleo.
- **Datos tratados:** nombre y cargo tal como aparecen en la sección pública «Conoce al equipo de contratación» de la oferta. La fuente es la oferta pública de LinkedIn; los datos no se obtienen del interesado.
- **Base jurídica:** interés legítimo de la persona usuaria (art. 6.1.f RGPD), con el test de tres partes documentado en `docs/dpia.md`.
- **Conservación:** el contacto de contratación solo vive en memoria durante la ejecución. No se escribe en disco, no sale de la máquina y no entra en el estado ni en los logs. La descripción de la oferta, que puede mencionar al equipo, tampoco se guarda. De cada oferta queda su ID de LinkedIn y su estado en `data/offer-state.sqlite`; de las que entran en la lista del día, también su título, empresa, ubicación, URL y puntuaciones en `data/shortlists/`, según «Datos locales y borrado».
- **Derechos:** acceso, rectificación, supresión, limitación, portabilidad y oposición. Se ejercen hablando directamente con la persona responsable del proyecto, que atiende la petición sin tratamiento adicional.
- **Más información:** `docs/dpia.md` y `docs/CONSTITUTION.md`, sección «Datos personales».

Si una versión futura persiste `hiring_contact`, esta exención decaerá y el aviso deberá reevaluarse antes de ese cambio.
