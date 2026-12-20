"""ODM Linux - native ONVIF device manager (library, CLI, GUI)."""

__version__ = "0.2.0"

from .onvif.client import OnvifDevice, OnvifError  # noqa: F401
from .onvif.discovery import discover, DiscoveredDevice  # noqa: F401
