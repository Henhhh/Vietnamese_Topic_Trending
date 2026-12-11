from __future__ import annotations

import os

DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql+psycopg://topic:topic@localhost:5432/topic"
)

# Browser origins allowed to call the API (the Vite dev server by default).
ALLOWED_ORIGINS = os.environ.get("ALLOWED_ORIGINS", "http://localhost:5173").split(",")

# Below this many articles in the baseline period no growth percentage is shown.
# Provisional (P5-2): on 5 Dec 2026, 14 of the 136 topics active in 24 hours had at least 3 articles in
# the previous 24 hours; with 5 only 4 did, with 2 the growth of 2 -> 4 articles would read as +100%.
MIN_BASELINE = 3

# A keyword needs at least this many articles in the range to be listed in the keyword trends.
# Provisional: with fewer, one burst of near-duplicate articles would top the growth ranking.
KEYWORD_MIN_COUNT = 5
