"""Composición de la carta de presentación y del CV personalizado (IA local).

`build_generate_document_service` recibe las rutas y los ajustes del modelo
por parámetro y no lee el entorno. `generate_cover_letter` y
`generate_personalized_cv` son las entradas del notebook: leen
`LOCAL_LLM_*` del `.env` de la raíz y del entorno, y escriben en
`data/applications/<id>/`. No envían nada ni candidatan.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import date
from pathlib import Path
from typing import Final

from job_helper.application.generate_application_document import (
    GenerateApplicationDocumentCommand,
    generate_application_document,
)
from job_helper.bootstrap.environment import project_environ
from job_helper.bootstrap.errors import DailyShortlistError
from job_helper.domain.application_document import DocumentKind
from job_helper.infrastructure.ai.local_llm import (
    LocalLlmError,
    LocalLlmSettings,
    LocalLlmSettingsError,
    LocalLlmTextGenerator,
)
from job_helper.infrastructure.storage.application_documents import (
    FileApplicationDocumentStore,
)
from job_helper.infrastructure.storage.document_templates import (
    FileDocumentTemplateSource,
    TemplateLoadError,
)
from job_helper.infrastructure.storage.offer_snapshots import (
    JsonOfferSnapshotStore,
    OfferSnapshotLoadError,
)
from job_helper.infrastructure.storage.profile import (
    FileProfileSource,
    ProfileLoadError,
)
from job_helper.shared.errors import DomainError
from job_helper.shared.project_paths import PROJECT_ROOT

_GENERIC_MESSAGE: Final = (
    "No se pudo generar el documento por un error técnico. "
    "Revisa la configuración local y vuelve a intentarlo."
)

_KNOWN_ERRORS: tuple[type[Exception], ...] = (
    DomainError,
    LocalLlmSettingsError,
    LocalLlmError,
    TemplateLoadError,
    ProfileLoadError,
    OfferSnapshotLoadError,
)


def build_generate_document_service(
    *,
    profile_path: Path,
    templates_dir: Path,
    data_dir: Path,
    settings: LocalLlmSettings,
) -> Callable[[GenerateApplicationDocumentCommand], Path]:
    """Devuelve el caso de uso `generate_application_document` listo para ejecutarse.

    Los snapshots salen de `data_dir/offer-snapshots/` y los documentos van a
    `data_dir/applications/<id>/`. Las plantillas `cover-letter.md` y `cv.md`
    se leen de `templates_dir`.
    """
    root = data_dir.expanduser().resolve()
    return generate_application_document(
        profile=FileProfileSource(profile_path),
        snapshots=JsonOfferSnapshotStore(root / "offer-snapshots"),
        templates=FileDocumentTemplateSource(templates_dir),
        generator=LocalLlmTextGenerator(settings),
        documents=FileApplicationDocumentStore(root / "applications"),
        today=date.today,
    )


def generate_cover_letter(
    offer_id: str,
    *,
    root: Path | None = None,
    environ: Mapping[str, str] | None = None,
) -> Path:
    """Genera `data/applications/<id>/cover-letter.md` y devuelve su ruta."""
    return _generate(DocumentKind.COVER_LETTER, offer_id, root=root, environ=environ)


def generate_personalized_cv(
    offer_id: str,
    *,
    root: Path | None = None,
    environ: Mapping[str, str] | None = None,
) -> Path:
    """Genera `data/applications/<id>/cv.md` y devuelve su ruta."""
    return _generate(DocumentKind.CV, offer_id, root=root, environ=environ)


def _generate(
    kind: DocumentKind,
    offer_id: str,
    *,
    root: Path | None,
    environ: Mapping[str, str] | None,
) -> Path:
    folder = PROJECT_ROOT if root is None else root
    env = project_environ(folder) if environ is None else environ
    try:
        settings = LocalLlmSettings.from_env(env)
        generate = build_generate_document_service(
            profile_path=folder / "profile.md",
            templates_dir=folder,
            data_dir=folder / "data",
            settings=settings,
        )
        command = GenerateApplicationDocumentCommand(offer_id=offer_id, kind=kind)
        return generate(command)
    except _KNOWN_ERRORS as error:
        raise DailyShortlistError(str(error)) from error
    except Exception as error:
        raise DailyShortlistError(_GENERIC_MESSAGE) from error
