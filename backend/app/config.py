from __future__ import annotations

import os

DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql+psycopg://topic:topic@localhost:5432/topic"
)

# Browser origins allowed to call the API (the Vite dev server by default).
ALLOWED_ORIGINS = os.environ.get("ALLOWED_ORIGINS", "http://localhost:5173").split(",")

# Below this many articles in the baseline period no growth percentage is shown.
# Placeholder until Person 5 sets the real threshold (docs/PLAN.md).
MIN_BASELINE = 5
