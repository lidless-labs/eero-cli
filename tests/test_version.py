import importlib
import importlib.metadata

import pytest
from packaging.version import Version

import eero_cli


def test_version_matches_installed_distribution():
    try:
        installed = importlib.metadata.version("eero-cli")
    except importlib.metadata.PackageNotFoundError:
        pytest.skip("eero-cli is not installed; run `pip install -e .` to check version metadata")
    assert eero_cli.__version__ == installed
    assert Version(eero_cli.__version__) >= Version("0.1.1")


def test_version_falls_back_when_not_installed(monkeypatch):
    def missing(name):
        raise importlib.metadata.PackageNotFoundError(name)

    monkeypatch.setattr(importlib.metadata, "version", missing)
    try:
        reloaded = importlib.reload(eero_cli)
        assert reloaded.__version__ == "0+unknown"
        Version(reloaded.__version__)  # still a valid PEP 440 version
    finally:
        monkeypatch.undo()
        importlib.reload(eero_cli)
