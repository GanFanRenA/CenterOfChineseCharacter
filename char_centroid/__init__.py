"""char_centroid: ink-mass centroid of every Han glyph in a pinned font.

Bootstrap vendored dependencies so the package runs without a global install.
"""
from __future__ import annotations

import os
import sys

_PACKAGE_DIR = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.dirname(_PACKAGE_DIR)
_VENDOR_DIR = os.path.join(_PROJECT_ROOT, "vendor")
if os.path.isdir(_VENDOR_DIR) and _VENDOR_DIR not in sys.path:
    sys.path.insert(0, _VENDOR_DIR)

__version__ = "0.1.0"

# Locked by WORKFLOW.md: bump on any change to the maths, coordinate system,
# charset definition, rendering flags, or reference metrics.
ALGORITHM_VERSION = "centroid-v1"

# Fixed rendering resolution (pixels per em).
PPEM = 256
