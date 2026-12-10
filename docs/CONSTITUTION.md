# Constitución

## Objetivo

Ayuda personal de búsqueda de empleo que recolecta y filtra ofertas de LinkedIn para una persona. La herramienta lista hasta cinco ofertas al día con una puntuación determinista, y cubre también la recolección y el filtrado. No usa modelos de IA ni APIs externas. No es un servicio multiusuario.

## Alcance

Entra: una persona en su ordenador; ofertas de LinkedIn; perfil local; criterios locales; sesión de Chrome dedicada, abierta a mano con un script; escritura en la caja de búsqueda y en la caja de ubicación del filtro de LinkedIn, y clics en los filtros de ubicación y fecha; filtros y puntuación deterministas; shortlist diaria; listas diarias guardadas; seguimiento local de candidaturas; estado local de las ofertas; documentación local; agentes del repositorio. Queda fuera: login automatizado, clics en resultados de LinkedIn, escritura en cualquier otro campo de LinkedIn, decisiones sobre personas, perfilado de personas, servicio remoto, datos de menores y cualquier servicio externo de IA.

## Principios

- El dominio no hace entrada ni salida.
- Capas claras: dominio, aplicación, infraestructura y shared; composición única en `job_helper.bootstrap`.
- Playwright solo en `infrastructure/browser/`; LangChain/LangGraph solo en `infrastructure/ai/`; PyYAML solo en `infrastructure/storage/`.
- Coste cero: la puntuación no usa modelos y job-helper no llama a ninguna API de pago.
- Sin servicio externo de IA, salvo lo que decida la persona.
- Privacidad: ficheros reales fuera de git; sin secretos en logs ni errores; puertos locales; en LinkedIn solo se escribe en la caja de búsqueda y en la caja de ubicación del filtro, y solo se hace clic en los filtros; trazas locales de Langfuse con retención de 30 días y borrado inmediato con `setup-langfuse reset --drop-data`.
- Honestidad: no afirmar cumplimiento legal; huecos declarados; no inventar datos.
- Riesgo aceptado: escribir en las cajas de LinkedIn y hacer clic en sus filtros puede contar como automatización que sus condiciones de uso no permiten. La persona usuaria conoce ese riesgo y lo acepta; no hay consulta legal sobre él.

## Datos personales

- **Rol en el tratamiento:** responsable
- **Interesados:** la persona que configura y usa el proyecto y las personas de terceros que aparecen en las ofertas leídas: reclutadores y equipos de contratación. Las ofertas públicas que mencionan personas sí se tratan como datos personales de terceros: su carácter profesional y su publicidad no excluyen el tratamiento (consulta legal respondida el 2026-12-02). No se tratan datos de menores de 14 años.
- **Base jurídica:** interés legítimo (RGPD 6.1.f) — la búsqueda de empleo de la persona usuaria. El test de tres partes (considerando 47) está documentado en `docs/dpia.md`.
- **Categorías especiales:** no
- **Encargados:** ninguno. job-helper no envía el perfil, las ofertas ni `hiring_contact` a ninguna API; ese contacto no se persiste.
- **Conservación:** de cada oferta se guarda en `data/offer-state.sqlite` su ID de LinkedIn, su estado y la fecha de marcado en UTC. De las ofertas que entran en la lista del día se guarda también, en `data/shortlists/`, lo que muestra la lista: título, empresa, modalidad, ubicación, URL, señales, tamaño y puntuaciones. El texto del perfil y las descripciones solo se leen en memoria durante la ejecución. El estado, las listas guardadas, el log de ejecuciones y el fichero de bloqueo se conservan en local hasta que la persona los borra a mano (RGPD 5.1.e).
- **Estado de la DPIA:** hecha el 2026-12-02 y revisada el 2026-12-03. Hay revalidaciones del 2026-12-04, por el cambio de la recolección, y del 2026-12-09, por la retirada de la memoria semántica y de la API de OpenCode y por las listas guardadas y el seguimiento de candidaturas, pendientes de revisión por la persona responsable. El historial de revisiones está en `docs/dpia.md`.
