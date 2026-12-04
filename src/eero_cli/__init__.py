"""eero-cli - tiny CLI for managing eero mesh devices."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("eero-cli")
except PackageNotFoundError:
    __version__ = "0+unknown"
