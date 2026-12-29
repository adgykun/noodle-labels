import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from fingerprint import DEFAULT_SYNONYMS, load_synonyms  # noqa: E402


@pytest.fixture(scope="session")
def synonyms():
    return load_synonyms(DEFAULT_SYNONYMS)
