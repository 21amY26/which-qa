#!/usr/bin/env python
"""CLI wrapper: python scripts/eval_knowledge_path.py"""

from __future__ import annotations

import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from eval.run_eval import main

if __name__ == "__main__":
    raise SystemExit(main())
