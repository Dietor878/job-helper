# job-helper

Guía para trabajar en este repositorio: documentos, comandos de verificación, flujo de trabajo e idioma.

Objetivo, alcance y principios: [docs/CONSTITUTION.md](docs/CONSTITUTION.md).

## Documentos

- [README.md](README.md): qué es, requisitos, arranque, fallos frecuentes y datos locales.
- [docs/USAGE.md](docs/USAGE.md): uso diario, puntuación, carta y CV, freno de riesgo y scripts.
- [docs/CONSTITUTION.md](docs/CONSTITUTION.md): objetivo, alcance, principios y datos personales.
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): capas, módulos, fronteras, errores y verificación.
- [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md): reglas, flujo y comprobaciones para contribuir.
- [docs/ai-act.md](docs/ai-act.md): clasificación orientativa del AI Act.
- [docs/dpia.md](docs/dpia.md): evaluación de impacto en protección de datos.
- [docs/security.md](docs/security.md): modelo de amenazas.
- [docs/system-card.md](docs/system-card.md): ficha del sistema.

## Comandos

- `uv sync`
- `uv run pytest`
- `uv run ruff check`
- `uv run ruff format --check`
- `uv run lint-imports`

## Cómo se trabaja

Simple mode. Rama base `staging`. Una tarea cada vez en `staging`. PR `staging` → `main` sin draft; la persona fusiona con merge commit. Commits en inglés, conventional commits. Spec, issue, PR y documentación en español. Verificación completa antes de entregar: `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run lint-imports`.

## Idioma

Documentación en español. Commits en inglés. Respuestas en español. Prosa declarativa y concreta.
