"""One structured JSON log line per question, written to stdout."""
from __future__ import annotations

import json
import sys


def log_event(**fields) -> None:
    sys.stdout.write(json.dumps(fields, default=str) + "\n")
    sys.stdout.flush()
