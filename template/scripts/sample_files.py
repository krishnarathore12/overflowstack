from __future__ import annotations

from pathlib import Path

SAMPLE_PLURAL = "notes"
SAMPLE_FOLDER = Path("scripts/sample")
MODELS = Path("backend/app/features") / SAMPLE_PLURAL / "models.py"
SOURCES = (
    Path("backend/app/features") / SAMPLE_PLURAL,
    Path("frontend/src/features") / SAMPLE_PLURAL,
    Path("frontend/src/routes") / f"{SAMPLE_PLURAL}.tsx",
    Path("frontend/e2e") / f"{SAMPLE_PLURAL}.spec.ts",
)
SKIPPED = {"__pycache__", ".DS_Store"}


def files_in(source: Path) -> list[Path]:
    found = [source] if source.is_file() else sorted(source.rglob("*"))
    return [path for path in found if path.is_file() and not SKIPPED & set(path.parts)]


def left_in_the_app(root: Path) -> list[Path]:
    return [source for source in SOURCES if files_in(root / source)]


def is_from_the_sample(path: str) -> bool:
    return any(Path(path).is_relative_to(source) for source in SOURCES)
