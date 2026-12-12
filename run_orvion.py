"""Unified ORVION launcher serving both the reasoning core and the Volumetric HUD on localhost:8000."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import uvicorn

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
os.environ.setdefault("PYTHONPATH", str(ROOT))


def main() -> None:
    port = int(os.getenv("ORVION_PORT", "8765"))
    print("=" * 64)
    print("  ORVION // Object-oriented Reasoning & Volumetric Nucleus")
    print("  Tagline : Think. Understand. Execute.")
    print(f"  Localhost: http://localhost:{port}")
    print("=" * 64)
    uvicorn.run("backend.main:app", host="127.0.0.1", port=port, log_level="info")


if __name__ == "__main__":
    main()
