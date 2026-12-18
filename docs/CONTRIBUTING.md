# Cómo contribuir a job-helper

## Contexto

job-helper es una ayuda personal para la búsqueda de empleo: recoge ofertas de LinkedIn, las puntúa de forma determinista y deja una shortlist diaria. Antes de proponer un cambio, lee:

- [README.md](../README.md): requisitos, arranque y datos locales.
- [USAGE.md](USAGE.md): uso diario y detalle de cada parte.
- [CONSTITUTION.md](CONSTITUTION.md): objetivo, alcance, principios y datos personales.
- [ARCHITECTURE.md](ARCHITECTURE.md): capas, fronteras y dónde va un archivo nuevo.
- [AGENTS.md](../AGENTS.md): comandos, flujo e idioma.

## Reglas que no se rompen

- La rama de trabajo es `staging`. Los cambios llegan a `main` solo por pull request.
- Una tarea cada vez en `staging`.
- El dominio no hace entrada ni salida. Playwright, LangChain/LangGraph y PyYAML se quedan en sus carpetas de `infrastructure/`.
- `.env`, `profile.md`, `criteria.yaml`, `cover-letter.md`, `cv.md`, `data/` y `.job-helper/` no se suben. Los ejemplos y las pruebas usan datos ficticios.
- Ni los logs ni los errores llevan secretos o datos personales.

## Qué cambios se aceptan

Entran correcciones, mejoras dentro del alcance, pruebas y documentación.

Quedan fuera el login automatizado, las candidaturas o envíos automáticos, el perfilado de personas, el servicio remoto y cualquier servicio externo de IA distinto de la API de OpenCode. La lista completa está en «Alcance», en [CONSTITUTION.md](CONSTITUTION.md).

Un cambio en los datos personales que se tratan, en su destino o en su conservación obliga a revisar también [dpia.md](dpia.md) y [security.md](security.md).

## Flujo de trabajo

1. Describe el cambio en una issue, en español.
2. Trabaja en `staging`.
3. Añade o ajusta las pruebas y la documentación que el cambio deje desfasada.
4. Haz los commits en inglés, con conventional commits; por ejemplo, `fix: handle empty location`.
5. Pasa las comprobaciones de la sección siguiente.
6. Abre la pull request de `staging` a `main`, en español y sin draft.
7. La persona responsable la revisa y la fusiona con merge commit.

## Comprobaciones antes de pedir revisión

```bash
uv sync
uv run pytest
uv run ruff check
uv run ruff format --check
uv run lint-imports
```

Los notebooks se guardan sin salidas, para que los datos de las ofertas no entren en git.

## Licencia

El proyecto se distribuye con la licencia GNU GPL versión 3, cuyo texto está en [LICENSE](../LICENSE).
