"""Pytest configuration: put the project root on sys.path so tests can
import the real modules as ``backend.app.<package>``."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
