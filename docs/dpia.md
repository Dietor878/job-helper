# Evaluación de impacto en la protección de datos (DPIA)

Reglamento (UE) 2016/679, art. 35. Fecha: 2026-12-01 · Revisión: 2026-12-09.

## Datos del proyecto

- **Rol en el tratamiento:** responsable.
- **Interesados:** la persona que configura y usa el proyecto y las personas de terceros que aparecen en las ofertas leídas: reclutadores y equipos de contratación. Las ofertas públicas que los mencionan se tratan como datos personales de terceros (consulta legal respondida el 2026-12-02). No se tratan datos de menores de 14 años.
- **Categorías especiales:** no.
- **Encargados:** ninguno. job-helper no envía datos personales a ninguna API.
- **Estado de la DPIA:** hecha el 2026-12-02 y revisada el 2026-12-03; las revalidaciones del 2026-12-04 y del 2026-12-09 están pendientes de revisión por la persona responsable. El historial de revisiones está al final de este documento.

## 1. Descripción del tratamiento y sus fines

La finalidad es recoger, filtrar y puntuar ofertas de LinkedIn para una persona, en su propio ordenador. La puntuación es determinista y valora ofertas contra el perfil; no toma decisiones sobre personas ni las perfila. El perfil se guarda en un fichero local ignorado por git. El tratamiento incluye el detalle de oferta: `extract_offer_detail` saca el texto visible de la descripción y de la sección «Conoce al equipo de contratación», que trae nombres y cargos de reclutadores —datos personales de terceros, de fuente pública y con carácter profesional—.

El tratamiento incluye también la shortlist diaria. El flujo de datos es este:

- Ningún dato sale de la máquina salvo la navegación por LinkedIn: no hay API de IA ni encargados. El perfil, el título y la descripción de cada oferta solo se leen en memoria durante la ejecución.
- `data/offer-state.sqlite` guarda solo el ID de LinkedIn, el estado de cada oferta (`visto`, `interesa`, `aplicado`, `entrevista` o `rechazado`) y la fecha de marcado en UTC. `visto` lo escribe la shortlist; los demás los marca la persona para seguir sus candidaturas.
- `data/shortlists/AAAA-MM-DD.json` guarda la lista de cada día con ofertas: ID, título, empresa, modalidad, ubicación, URL, señales de confianza, tamaño y puntuaciones de, como máximo, cinco ofertas por ejecución. No guarda la descripción ni `hiring_contact`.

Plazos de conservación:

- El texto del perfil y las descripciones de las ofertas no se guardan: solo viven en memoria durante la ejecución. Los títulos solo se guardan para las ofertas de la lista del día, en `data/shortlists/`.
- `hiring_contact` vive solo en memoria durante la ejecución: no se escribe en disco, no entra en el estado, en los errores ni en el log.
- Las URLs de las ofertas abiertas quedan solo como visitas saneadas registradas por el freno en `data/runs.jsonl`, que también recoge cada ejecución de la shortlist.
- La recolección escribe en LinkedIn la consulta y la ubicación que salen de `criteria.yaml`: los roles y la modalidad en la caja de búsqueda, y la ubicación en su filtro. Son los mismos datos que antes iban en la URL. No se recoge ningún campo nuevo, y la fecha se aplica con clics en el filtro de fecha.
- Si una versión futura persiste `hiring_contact`, la conservación y el aviso del art. 14.5.b se reevalúan antes de ese cambio.
- `profile.md` y `criteria.yaml` se conservan en la máquina de la persona hasta que los edita o borra a mano, sin borrado automático.
- El log de ejecuciones (`data/runs.jsonl`), el fichero de bloqueo (`data/run-block`), el estado con su fecha de marcado (`data/offer-state.sqlite`) y las listas guardadas (`data/shortlists/`) se conservan en `data/`, ignorado por git, hasta que la persona los borra a mano.
- Las trazas de Langfuse se conservan 30 días.

## 2. Necesidad y proporcionalidad

Base jurídica decidida: interés legítimo (RGPD 6.1.f). La exención de actividad estrictamente personal (RGPD 2.2.c) no ampara el tratamiento: el criterio del TJUE en C-212/13 y C-101/01 no la extiende a la búsqueda de empleo cuando hay datos de terceros. Los nombres del equipo de contratación son datos de terceros. El test de tres partes del considerando 47 se documenta aquí:

- **Interés:** real y lícito — la búsqueda de empleo de la propia persona, finalidad personal declarada en `docs/CONSTITUTION.md`.
- **Necesidad:** saber quién contrata antes de decidir si se visita un perfil aporta a esa búsqueda y no hay medio menos invasivo dentro de la herramienta para obtener el mismo dato de la oferta.
- **Equilibrio:** el impacto sobre los reclutadores es mínimo: dato profesional de una oferta pública, tratamiento local en la máquina de la persona, sin difusión, sin perfilado ni decisiones sobre esas personas. El contacto de contratación solo vive en memoria y no se persiste. El título y la descripción de la oferta, que pueden mencionar al equipo, tampoco se guardan ni salen de la máquina; de cada oferta solo queda su ID de LinkedIn y su estado. La información al interesado se presta por el cauce del RGPD 14.5.b: informar individualmente a cada reclutador es un esfuerzo desproporcionado; el aviso publicado en el README, sección «Aviso a equipos de contratación», sustituye la notificación individual y mantiene el equilibrio. La exención decae si `hiring_contact` llega a persistirse.

Los datos se guardan en local y los ficheros reales están fuera de git; los puertos de depuración y de Langfuse escuchan solo en 127.0.0.1.

## 3. Riesgos para los derechos de los interesados

| Riesgo | Probabilidad | Gravedad | Ítem y artículo |
| --- | --- | --- | --- |
| Recoger más campos de los necesarios del perfil | baja | media | DP-01, RGPD 5 |
| Exponer la cookie de sesión o secretos en registros | baja | alta | DP-11, RGPD 32 |
| Conservar el perfil y los criterios locales sin borrado automático | media | media | DP-01, RGPD 5 |
| Añadir puntuación o ranking sin revisar impacto | media | media | DP-14, RGPD 35 |
| Recoger nombres de terceros del equipo de contratación sin informarles individualmente | media | baja | DP-06, DP-01, RGPD 14, RGPD 5 |
| Revelar cuándo la persona actuó sobre una oferta: `marked_at` guarda la fecha de `interesa`, `aplicado`, `entrevista` y `rechazado`, que sí son acciones de la persona; la de `visto` la escribe la shortlist al evaluar la oferta | media | baja | DP-01, RGPD 5 |
| Conservar títulos y empresas de las ofertas de la lista del día, que junto con el seguimiento dibujan el historial de búsqueda de la persona | media | baja | DP-01, RGPD 5 |

La puntuación valora ofertas contra el perfil; no valora personas, así que DP-08 no aplica.

Los interesados son la persona que configura y usa el proyecto y los reclutadores mencionados en las ofertas. Probabilidad y gravedad son una valoración orientativa: para la persona, sobre su propia situación; para los reclutadores, un impacto bajo porque el dato es profesional, público en su fuente, tratado en local, sin difusión, sin perfilado y solo en memoria.

## 4. Medidas previstas

| Riesgo | Medida | Estado |
| --- | --- | --- |
| Campos de más | Solo los campos que pide la rúbrica; plantillas ficticias versionadas; el log de ejecuciones recoge solo las claves de su contrato y la URL sin consulta ni fragmento | revisar |
| Cookie o secretos en registros | .env, .job-helper/ y data/ ignorados; errores sin valores de cookie; el log de ejecuciones solo recoge la señal con su marcador y su origen, fechas, límites, URLs saneadas, avisos y el resultado final; el fichero de bloqueo solo recoge señal y fecha | implementado en chrome_session.py, run_brake.py, run_block.py y run_log.py |
| Conservación sin borrado automático | Plazos documentados en la sección 1: no se guardan perfiles, títulos ni descripciones; la persona borra los ficheros locales a mano cuando deja de buscar | documentado; borrado manual |
| Puntuación sin revisar | Puntuación determinista (`score_offer`), sin modelo ni azar y sin valoración de personas. Repetir la DPIA al añadir un modelo que puntúe | implementado en fit_score.py; revisado con la shortlist |
| Datos de terceros del equipo de contratación | Del detalle solo se extraen descripción, contacto, señales y tamaño (`extract_offer_detail`), sin imágenes ni otras secciones; `hiring_contact` vive solo en memoria, sin persistencia, y no entra en el estado, los errores ni el log; fixtures de tests con datos ficticios; aviso publicado en el README (RGPD 14.5.b) | implementado en offer_detail.py y linkedin_jobs.py; documentado en el README y en la sección 2 |
| Listas guardadas con títulos y empresas | Solo se guardan las ofertas de la lista del día, como máximo cinco por ejecución, con los campos que ya muestra el notebook; sin descripción ni `hiring_contact`; en `data/`, ignorado por git; la persona borra `data/shortlists/` o el fichero de un día cuando quiere | implementado en shortlist_archive.py; borrado manual |
| Fecha de marcado que revela el comportamiento de la persona | El registro guarda solo el estado y la fecha en UTC, sin campos adicionales. La fecha de `visto` la escribe la shortlist al evaluar la oferta, y la de `rechazado` y `aplicado` la escribe el adaptador al llamar a los atajos. Todas siguen el plazo del estado, se borran a mano con `data/offer-state.sqlite`, ninguna lectura del código las usa ni las envía fuera, y `data/` está ignorada por git | implementado en offer_state.py; borrado manual |

Las medidas las revisa la persona responsable, que es la única interesada principal. Los reclutadores son terceros interesados con un impacto mínimo según la sección 3.

## Registro local de trazas

- **Monitoreo local de trazas:** Langfuse v4.90.0 se activó con setup-langfuse en el equipo de la autoría original del proyecto. Es opcional: en esta copia no hay carpeta `.langfuse/` y no hay trazas.
- **Dónde se guardan:** contenedores locales bajo .langfuse/ (Langfuse, Langfuse worker, ClickHouse 25.12, Postgres 17.12, Redis 7.4.12 y MinIO), enlazados solo a 127.0.0.1.
- **Retención documentada:** 30 días; `reset --drop-data` borra los datos locales de inmediato, tras confirmación de la persona; no quedan datos tras el reset.
- **Ámbito y acceso:** solo la persona en su máquina; las trazas no salen del equipo; sin telemetría anónima del producto.
- **Revisión y borrado anticipado:** la persona que configura el proyecto revisa las trazas; el borrado anticipado se hace con `setup-langfuse reset --drop-data`.

## Revisión

La persona que configura el proyecto revisa esta evaluación antes de añadir un encargado o una API externa, añadir un modelo que puntúe ofertas, persistir `hiring_contact` o añadir cualquier otro tratamiento de datos personales.

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.

## Historial de revisiones

- **2026-12-01:** evaluación inicial, con la entrevista con la persona responsable. Base jurídica, finalidad, medidas y plazos de las secciones 1 a 4 de la versión inicial.
- **2026-12-02:** revisión de la primera versión. La persona responsable cerró los huecos y dio por revisadas las medidas. La única interesada era ella.
- **2026-12-02:** revalidación al entrar los reclutadores como terceros. Se añadieron la categoría de interesados, el test de tres partes de la sección 2, el riesgo y la medida de las secciones 3 y 4, y el aviso del art. 14.5.b en el README. La premisa inicial, «responsable e interesado coinciden y no hay derechos de terceros en juego», quedó corregida: los nombres del equipo de contratación son datos de terceros. Consulta legal respondida con las fuentes CELEX 32016R0679, 62013CJ0212, 62016CJ0434 y 62001CJ0101.
- **2026-12-03:** revalidación al entrar la shortlist diaria, la API de OpenCode y la memoria semántica. Las secciones 1 a 4 se revisaron. Consultas legales respondidas sobre el encargo y la conservación del texto de ofertas en la memoria; la verificación del contrato de encargo sigue pendiente.
- **2026-12-03:** revalidación al añadir los estados `rechazado` y `aplicado` con su fecha de marcado. El plazo no cambia con los estados nuevos.
- **2026-12-04:** revalidación al cambiar la recolección. La búsqueda escribe la consulta y la ubicación en LinkedIn y hace clic en los filtros, en lugar de construir URLs. Los datos que salen de la máquina, su destino y las medidas no cambian; la base jurídica, los plazos y la conclusión no cambian. Pendiente de revisión por la persona responsable.
- **2026-12-09:** revalidación al añadir las listas guardadas (`data/shortlists/`) y el seguimiento de candidaturas (estados `interesa` y `entrevista`). Se conservan el título, la empresa, la ubicación, la URL y las puntuaciones de las ofertas de la lista del día; la descripción y `hiring_contact` siguen sin guardarse. No sale ningún dato nuevo de la máquina. Pendiente de revisión por la persona responsable.
- **2026-12-09:** revalidación al quitar la memoria semántica (Mem0 y Qdrant) y la API de OpenCode. Desaparecen el encargado, el envío del perfil y de las ofertas fuera de la máquina y la conservación de descripciones; de cada oferta solo queda su ID y su estado. Los riesgos y medidas ligados a la API y a la memoria salen de las secciones 3 y 4. Pendiente de revisión por la persona responsable.

Fuentes: `docs/CONSTITUTION.md`, sección «Datos personales»; `README.md`; `.env.example`; `.gitignore`; `.langfuse/docker-compose.yml`; `src/job_helper/domain/deduplication.py`, `src/job_helper/domain/offer_detail.py`, `src/job_helper/domain/search_url.py`, `src/job_helper/domain/risk_signal.py`, `src/job_helper/application/run_brake.py`, `src/job_helper/application/build_daily_shortlist.py`, `src/job_helper/application/offer_state_store.py`, `src/job_helper/infrastructure/storage/run_block.py`, `src/job_helper/infrastructure/storage/run_log.py`, `src/job_helper/infrastructure/browser/linkedin_jobs.py`, `src/job_helper/infrastructure/browser/open_chrome.py`, `src/job_helper/infrastructure/ai/offer_state.py`, `src/job_helper/bootstrap/daily_shortlist.py`, `src/job_helper/bootstrap/list_daily_shortlist.py`; entrevista (2026-12-01); consultas legales respondidas (2026-12-02 y 2026-12-03).
