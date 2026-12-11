"""Insert the fixed reference data: 4 sources, 5 categories, 20 feeds.

Run from the repository root: python -m backend.app.seed
"""
from __future__ import annotations

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from backend.app.db import make_session
from backend.app.models import Category, Feed, Source
from collector.config import FEEDS

CATEGORY_NAMES = {
    "thoi-su": "Thời sự",
    "the-gioi": "Thế giới",
    "kinh-te": "Kinh tế",
    "cong-nghe": "Công nghệ",
    "the-thao": "Thể thao",
}


def seed(session: Session) -> None:
    """Insert the 4 sources, 5 categories and 20 feeds; safe to run again."""
    sources = {feed.source_code: feed.source_name for feed in FEEDS}
    session.execute(
        insert(Source).values([{"code": c, "name": n} for c, n in sources.items()]).on_conflict_do_nothing()
    )
    session.execute(
        insert(Category)
        .values([{"code": c, "name": n} for c, n in CATEGORY_NAMES.items()])
        .on_conflict_do_nothing()
    )
    session.execute(
        insert(Feed)
        .values(
            [
                {
                    "feed_id": f.feed_id,
                    "source_code": f.source_code,
                    "category_code": f.category_code,
                    "rss_url": f.url,
                }
                for f in FEEDS
            ]
        )
        .on_conflict_do_nothing()
    )
    session.commit()


if __name__ == "__main__":
    with make_session() as session:
        seed(session)
    print(f"Seeded {len(set(f.source_code for f in FEEDS))} sources, {len(CATEGORY_NAMES)} categories, {len(FEEDS)} feeds.")
