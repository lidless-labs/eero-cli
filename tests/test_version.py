from importlib.metadata import version

from packaging.version import Version

import eero_cli


def test_version_matches_installed_distribution():
    assert eero_cli.__version__ == version("eero-cli")
    assert Version(eero_cli.__version__) >= Version("0.1.1")
