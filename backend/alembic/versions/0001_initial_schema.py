"""initial schema

Revision ID: 0001
Revises: 
"""
from alembic import op
import sqlalchemy as sa


revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS unaccent")  # used by GET /api/topics?q=
    op.create_table('categories',
    sa.Column('code', sa.Text(), nullable=False),
    sa.Column('name', sa.Text(), nullable=False),
    sa.PrimaryKeyConstraint('code')
    )
    op.create_table('runs',
    sa.Column('run_id', sa.Integer(), sa.Identity(always=True), nullable=False),
    sa.Column('started_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('status', sa.Text(), nullable=False),
    sa.Column('data_as_of', sa.DateTime(timezone=True), nullable=True),
    sa.Column('new_article_count', sa.Integer(), server_default='0', nullable=False),
    sa.Column('duplicate_count', sa.Integer(), server_default='0', nullable=False),
    sa.Column('failed_feed_count', sa.Integer(), server_default='0', nullable=False),
    sa.Column('error_message', sa.Text(), nullable=True),
    sa.CheckConstraint("status IN ('running','completed','partial','failed')", name='ck_runs_status'),
    sa.PrimaryKeyConstraint('run_id')
    )
    op.create_table('sources',
    sa.Column('code', sa.Text(), nullable=False),
    sa.Column('name', sa.Text(), nullable=False),
    sa.PrimaryKeyConstraint('code')
    )
    op.create_table('articles',
    sa.Column('article_id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('source_code', sa.Text(), nullable=False),
    sa.Column('url', sa.Text(), nullable=False),
    sa.Column('title', sa.Text(), nullable=False),
    sa.Column('description', sa.Text(), server_default='', nullable=False),
    sa.Column('published_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('first_seen_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('last_seen_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('effective_at', sa.DateTime(timezone=True), sa.Computed('COALESCE(published_at, first_seen_at)', persisted=True), nullable=False),
    sa.ForeignKeyConstraint(['source_code'], ['sources.code'], ),
    sa.PrimaryKeyConstraint('article_id'),
    sa.UniqueConstraint('source_code', 'url')
    )
    op.create_index('ix_articles_effective', 'articles', [sa.literal_column('effective_at DESC'), sa.literal_column('article_id DESC')], unique=False)
    op.create_table('feeds',
    sa.Column('feed_id', sa.Integer(), autoincrement=False, nullable=False),
    sa.Column('source_code', sa.Text(), nullable=False),
    sa.Column('category_code', sa.Text(), nullable=False),
    sa.Column('rss_url', sa.Text(), nullable=False),
    sa.ForeignKeyConstraint(['category_code'], ['categories.code'], ),
    sa.ForeignKeyConstraint(['source_code'], ['sources.code'], ),
    sa.PrimaryKeyConstraint('feed_id'),
    sa.UniqueConstraint('rss_url'),
    sa.UniqueConstraint('source_code', 'category_code')
    )
    op.create_table('run_steps',
    sa.Column('run_id', sa.Integer(), nullable=False),
    sa.Column('step', sa.Text(), nullable=False),
    sa.Column('status', sa.Text(), nullable=False),
    sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("status IN ('completed','running','pending','failed')", name='ck_run_steps_status'),
    sa.CheckConstraint("step IN ('collect','nlp','cluster','score')", name='ck_run_steps_step'),
    sa.ForeignKeyConstraint(['run_id'], ['runs.run_id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('run_id', 'step')
    )
    op.create_table('article_feeds',
    sa.Column('article_id', sa.BigInteger(), nullable=False),
    sa.Column('feed_id', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['article_id'], ['articles.article_id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['feed_id'], ['feeds.feed_id'], ),
    sa.PrimaryKeyConstraint('article_id', 'feed_id')
    )
    op.create_table('article_keywords',
    sa.Column('article_id', sa.BigInteger(), nullable=False),
    sa.Column('keyword', sa.Text(), nullable=False),
    sa.ForeignKeyConstraint(['article_id'], ['articles.article_id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('article_id', 'keyword')
    )
    op.create_table('feed_run_results',
    sa.Column('run_id', sa.Integer(), nullable=False),
    sa.Column('feed_id', sa.Integer(), nullable=False),
    sa.Column('status', sa.Text(), nullable=False),
    sa.Column('fetched_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('new_article_count', sa.Integer(), server_default='0', nullable=False),
    sa.Column('error_message', sa.Text(), nullable=True),
    sa.CheckConstraint("status IN ('ok','error')", name='ck_feed_run_results_status'),
    sa.ForeignKeyConstraint(['feed_id'], ['feeds.feed_id'], ),
    sa.ForeignKeyConstraint(['run_id'], ['runs.run_id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('run_id', 'feed_id')
    )
    op.create_table('topics',
    sa.Column('topic_id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('title', sa.Text(), nullable=False),
    sa.Column('keywords', sa.ARRAY(sa.Text()), server_default='{}', nullable=False),
    sa.Column('representative_article_id', sa.BigInteger(), nullable=True),
    sa.Column('first_seen_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['representative_article_id'], ['articles.article_id'], ),
    sa.PrimaryKeyConstraint('topic_id')
    )
    op.create_table('topic_articles',
    sa.Column('article_id', sa.BigInteger(), nullable=False),
    sa.Column('topic_id', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['article_id'], ['articles.article_id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['topic_id'], ['topics.topic_id'], ),
    sa.PrimaryKeyConstraint('article_id')
    )
    op.create_index('ix_topic_articles_topic', 'topic_articles', ['topic_id'], unique=False)
    op.create_table('topic_hourly_counts',
    sa.Column('topic_id', sa.BigInteger(), nullable=False),
    sa.Column('hour_start', sa.DateTime(timezone=True), nullable=False),
    sa.Column('source_code', sa.Text(), nullable=False),
    sa.Column('article_count', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['source_code'], ['sources.code'], ),
    sa.ForeignKeyConstraint(['topic_id'], ['topics.topic_id'], ),
    sa.PrimaryKeyConstraint('topic_id', 'hour_start', 'source_code')
    )
    op.create_table('topic_scores',
    sa.Column('topic_id', sa.BigInteger(), nullable=False),
    sa.Column('run_id', sa.Integer(), nullable=False),
    sa.Column('score', sa.Numeric(precision=5, scale=2), nullable=False),
    sa.Column('status', sa.Text(), nullable=False),
    sa.CheckConstraint("status IN ('rising','new','stable','falling')", name='ck_topic_scores_status'),
    sa.CheckConstraint('score BETWEEN 0 AND 100', name='ck_topic_scores_score'),
    sa.ForeignKeyConstraint(['run_id'], ['runs.run_id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['topic_id'], ['topics.topic_id'], ),
    sa.PrimaryKeyConstraint('topic_id', 'run_id')
    )


def downgrade() -> None:
    op.drop_table('topic_scores')
    op.drop_table('topic_hourly_counts')
    op.drop_index('ix_topic_articles_topic', table_name='topic_articles')
    op.drop_table('topic_articles')
    op.drop_table('topics')
    op.drop_table('feed_run_results')
    op.drop_table('article_keywords')
    op.drop_table('article_feeds')
    op.drop_table('run_steps')
    op.drop_table('feeds')
    op.drop_index('ix_articles_effective', table_name='articles')
    op.drop_table('articles')
    op.drop_table('sources')
    op.drop_table('runs')
    op.drop_table('categories')
