"""AURELIUS CAPITAL — operating modes and DEMO isolation.

Modes share components but NEVER share statistics or records. DEMO data is
synthetic, permanently labelled, and isolated from real data.
"""

from __future__ import annotations

from enum import Enum

DEMO_NAMESPACE = "demo"


class Mode(str, Enum):
    LIVE = "LIVE"
    PAPER = "PAPER"
    REPLAY = "REPLAY"
    DEMO = "DEMO"


def is_demo(mode: Mode | str) -> bool:
    """Return True only for the DEMO mode."""
    if isinstance(mode, Mode):
        return mode is Mode.DEMO
    return str(mode).upper() == Mode.DEMO.value


def demo_namespace() -> str:
    """Return the namespace reserved for synthetic DEMO records."""
    return DEMO_NAMESPACE


def assert_not_mixed(mode: Mode | str, namespace: str) -> None:
    """Raise ValueError if a DEMO namespace is used with a real mode, or vice versa.

    - DEMO namespace + real mode (LIVE/PAPER/REPLAY) -> error.
    - Real namespace + DEMO mode -> error.
    """
    mode_value = mode.value if isinstance(mode, Mode) else str(mode).upper()
    ns = str(namespace or "").strip().lower()
    demo_mode = mode_value == Mode.DEMO.value
    demo_ns = ns == DEMO_NAMESPACE
    if demo_mode != demo_ns:
        raise ValueError(
            "Mixed mode/namespace: mode=%r namespace=%r — "
            "DEMO mode requires the demo namespace and real modes require "
            "a non-demo namespace." % (mode_value, namespace)
        )
