"""Version and public GitHub Releases metadata for Centro Jefatura."""

from __future__ import annotations

import os

APP_NAME = "Centro Jefatura"
APP_SLUG = "centro-jefatura"
APP_VERSION = "1.4.1"
DEFAULT_GITHUB_REPO = "Chyszer1/centro-jefatura"


def get_github_repo() -> str:
    return (os.environ.get("CENTRO_JEFATURA_GITHUB_REPO") or DEFAULT_GITHUB_REPO).strip()
