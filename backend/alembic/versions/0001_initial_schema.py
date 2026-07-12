"""initial schema

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-07-04 12:00:00.000000
"""

from __future__ import annotations

from alembic import op

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")

    op.execute(
        """
        CREATE TABLE users (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            email VARCHAR(320) UNIQUE,
            youtube_account_id VARCHAR(128) UNIQUE,
            display_name VARCHAR(255),
            timezone VARCHAR(64) NOT NULL DEFAULT 'UTC',
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE channels (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            youtube_channel_id VARCHAR(64) NOT NULL UNIQUE,
            name VARCHAR(255) NOT NULL,
            handle VARCHAR(255),
            url TEXT,
            thumbnail_url TEXT,
            subscriber_count INTEGER,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE videos (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            youtube_video_id VARCHAR(32) NOT NULL UNIQUE,
            channel_id UUID REFERENCES channels(id) ON DELETE SET NULL,
            title TEXT NOT NULL,
            description TEXT,
            duration_seconds INTEGER,
            published_at TIMESTAMPTZ,
            url TEXT NOT NULL,
            thumbnail_url TEXT,
            language VARCHAR(16),
            view_count INTEGER,
            like_count INTEGER,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE watch_sessions (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            video_id UUID NOT NULL REFERENCES videos(id) ON DELETE CASCADE,
            started_at TIMESTAMPTZ NOT NULL,
            ended_at TIMESTAMPTZ,
            last_position_seconds DOUBLE PRECISION NOT NULL DEFAULT 0,
            duration_watched_seconds DOUBLE PRECISION NOT NULL DEFAULT 0,
            completion_ratio DOUBLE PRECISION NOT NULL DEFAULT 0,
            rewatch_count INTEGER NOT NULL DEFAULT 0,
            liked BOOLEAN,
            source VARCHAR(32) NOT NULL DEFAULT 'extension',
            detected_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE transcripts (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            video_id UUID NOT NULL UNIQUE REFERENCES videos(id) ON DELETE CASCADE,
            language VARCHAR(16),
            source VARCHAR(64) NOT NULL DEFAULT 'youtube',
            raw_text TEXT NOT NULL,
            cleaned_text TEXT NOT NULL,
            fetched_at TIMESTAMPTZ,
            word_count INTEGER NOT NULL DEFAULT 0,
            status VARCHAR(32) NOT NULL DEFAULT 'ready',
            error_message TEXT,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE transcript_chunks (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            transcript_id UUID NOT NULL REFERENCES transcripts(id) ON DELETE CASCADE,
            video_id UUID NOT NULL REFERENCES videos(id) ON DELETE CASCADE,
            chunk_index INTEGER NOT NULL,
            start_seconds DOUBLE PRECISION NOT NULL,
            end_seconds DOUBLE PRECISION NOT NULL,
            text TEXT NOT NULL,
            token_count INTEGER NOT NULL,
            search_vector TSVECTOR GENERATED ALWAYS AS
                (to_tsvector('english', coalesce(text, ''))) STORED,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT uq_transcript_chunks_index UNIQUE (transcript_id, chunk_index)
        );

        CREATE TABLE embeddings (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            chunk_id UUID NOT NULL UNIQUE REFERENCES transcript_chunks(id) ON DELETE CASCADE,
            video_id UUID NOT NULL REFERENCES videos(id) ON DELETE CASCADE,
            model VARCHAR(128) NOT NULL,
            dimensions INTEGER NOT NULL,
            vector VECTOR(1536) NOT NULL,
            content_hash VARCHAR(64) NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE entities (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            name VARCHAR(512) NOT NULL,
            normalized_name VARCHAR(512) NOT NULL,
            entity_type VARCHAR(64) NOT NULL,
            external_id VARCHAR(255),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT uq_entities_normalized_type UNIQUE (normalized_name, entity_type)
        );

        CREATE TABLE entity_mentions (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            entity_id UUID NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
            video_id UUID NOT NULL REFERENCES videos(id) ON DELETE CASCADE,
            transcript_id UUID NOT NULL REFERENCES transcripts(id) ON DELETE CASCADE,
            chunk_id UUID NOT NULL REFERENCES transcript_chunks(id) ON DELETE CASCADE,
            text_span VARCHAR(512) NOT NULL,
            start_seconds DOUBLE PRECISION NOT NULL,
            end_seconds DOUBLE PRECISION NOT NULL,
            char_start INTEGER,
            char_end INTEGER,
            confidence DOUBLE PRECISION NOT NULL DEFAULT 1,
            extractor VARCHAR(64) NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE topics (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            slug VARCHAR(255) NOT NULL UNIQUE,
            name VARCHAR(255) NOT NULL,
            description TEXT,
            parent_topic_id UUID REFERENCES topics(id) ON DELETE SET NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE topic_scores (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            topic_id UUID NOT NULL REFERENCES topics(id) ON DELETE CASCADE,
            video_id UUID NOT NULL REFERENCES videos(id) ON DELETE CASCADE,
            chunk_id UUID REFERENCES transcript_chunks(id) ON DELETE CASCADE,
            score DOUBLE PRECISION NOT NULL,
            method VARCHAR(64) NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE keywords (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            video_id UUID NOT NULL REFERENCES videos(id) ON DELETE CASCADE,
            chunk_id UUID NOT NULL REFERENCES transcript_chunks(id) ON DELETE CASCADE,
            keyword VARCHAR(255) NOT NULL,
            normalized_keyword VARCHAR(255) NOT NULL,
            score DOUBLE PRECISION NOT NULL,
            method VARCHAR(64) NOT NULL,
            start_seconds DOUBLE PRECISION NOT NULL,
            end_seconds DOUBLE PRECISION NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE detected_urls (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            video_id UUID NOT NULL REFERENCES videos(id) ON DELETE CASCADE,
            chunk_id UUID NOT NULL REFERENCES transcript_chunks(id) ON DELETE CASCADE,
            url TEXT NOT NULL,
            domain VARCHAR(255) NOT NULL,
            start_seconds DOUBLE PRECISION NOT NULL,
            end_seconds DOUBLE PRECISION NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE books (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            title VARCHAR(512) NOT NULL,
            normalized_title VARCHAR(512) NOT NULL UNIQUE,
            author VARCHAR(255),
            isbn VARCHAR(32) UNIQUE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE book_mentions (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            book_id UUID NOT NULL REFERENCES books(id) ON DELETE CASCADE,
            video_id UUID NOT NULL REFERENCES videos(id) ON DELETE CASCADE,
            chunk_id UUID NOT NULL REFERENCES transcript_chunks(id) ON DELETE CASCADE,
            mention_text VARCHAR(512) NOT NULL,
            start_seconds DOUBLE PRECISION NOT NULL,
            end_seconds DOUBLE PRECISION NOT NULL,
            confidence DOUBLE PRECISION NOT NULL DEFAULT 1,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE frameworks (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            name VARCHAR(255) NOT NULL,
            normalized_name VARCHAR(255) NOT NULL UNIQUE,
            category VARCHAR(128),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE framework_mentions (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            framework_id UUID NOT NULL REFERENCES frameworks(id) ON DELETE CASCADE,
            video_id UUID NOT NULL REFERENCES videos(id) ON DELETE CASCADE,
            chunk_id UUID NOT NULL REFERENCES transcript_chunks(id) ON DELETE CASCADE,
            mention_text VARCHAR(255) NOT NULL,
            start_seconds DOUBLE PRECISION NOT NULL,
            end_seconds DOUBLE PRECISION NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE products (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            name VARCHAR(255) NOT NULL,
            normalized_name VARCHAR(255) NOT NULL UNIQUE,
            company_entity_id UUID REFERENCES entities(id) ON DELETE SET NULL,
            category VARCHAR(128),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE product_mentions (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            product_id UUID NOT NULL REFERENCES products(id) ON DELETE CASCADE,
            video_id UUID NOT NULL REFERENCES videos(id) ON DELETE CASCADE,
            chunk_id UUID NOT NULL REFERENCES transcript_chunks(id) ON DELETE CASCADE,
            mention_text VARCHAR(255) NOT NULL,
            start_seconds DOUBLE PRECISION NOT NULL,
            end_seconds DOUBLE PRECISION NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE technologies (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            name VARCHAR(255) NOT NULL,
            normalized_name VARCHAR(255) NOT NULL UNIQUE,
            category VARCHAR(128),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE technology_mentions (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            technology_id UUID NOT NULL REFERENCES technologies(id) ON DELETE CASCADE,
            video_id UUID NOT NULL REFERENCES videos(id) ON DELETE CASCADE,
            chunk_id UUID NOT NULL REFERENCES transcript_chunks(id) ON DELETE CASCADE,
            mention_text VARCHAR(255) NOT NULL,
            start_seconds DOUBLE PRECISION NOT NULL,
            end_seconds DOUBLE PRECISION NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE programming_languages (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            name VARCHAR(128) NOT NULL,
            normalized_name VARCHAR(128) NOT NULL UNIQUE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE programming_language_mentions (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            programming_language_id UUID NOT NULL REFERENCES programming_languages(id) ON DELETE CASCADE,
            video_id UUID NOT NULL REFERENCES videos(id) ON DELETE CASCADE,
            chunk_id UUID NOT NULL REFERENCES transcript_chunks(id) ON DELETE CASCADE,
            mention_text VARCHAR(128) NOT NULL,
            start_seconds DOUBLE PRECISION NOT NULL,
            end_seconds DOUBLE PRECISION NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE currencies (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            code VARCHAR(3) NOT NULL UNIQUE,
            symbol VARCHAR(8),
            name VARCHAR(64) NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE currency_mentions (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            currency_id UUID REFERENCES currencies(id) ON DELETE SET NULL,
            video_id UUID NOT NULL REFERENCES videos(id) ON DELETE CASCADE,
            chunk_id UUID NOT NULL REFERENCES transcript_chunks(id) ON DELETE CASCADE,
            mention_text VARCHAR(64) NOT NULL,
            amount DOUBLE PRECISION,
            start_seconds DOUBLE PRECISION NOT NULL,
            end_seconds DOUBLE PRECISION NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE financial_metrics (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            video_id UUID NOT NULL REFERENCES videos(id) ON DELETE CASCADE,
            chunk_id UUID NOT NULL REFERENCES transcript_chunks(id) ON DELETE CASCADE,
            metric_name VARCHAR(128) NOT NULL,
            value DOUBLE PRECISION,
            unit VARCHAR(32),
            currency_id UUID REFERENCES currencies(id) ON DELETE SET NULL,
            period_text VARCHAR(128),
            mention_text VARCHAR(255) NOT NULL,
            start_seconds DOUBLE PRECISION NOT NULL,
            end_seconds DOUBLE PRECISION NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE statistic_mentions (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            video_id UUID NOT NULL REFERENCES videos(id) ON DELETE CASCADE,
            chunk_id UUID NOT NULL REFERENCES transcript_chunks(id) ON DELETE CASCADE,
            label VARCHAR(128),
            value DOUBLE PRECISION,
            unit VARCHAR(32),
            mention_text VARCHAR(255) NOT NULL,
            start_seconds DOUBLE PRECISION NOT NULL,
            end_seconds DOUBLE PRECISION NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE date_mentions (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            video_id UUID NOT NULL REFERENCES videos(id) ON DELETE CASCADE,
            chunk_id UUID NOT NULL REFERENCES transcript_chunks(id) ON DELETE CASCADE,
            date_value DATE,
            mention_text VARCHAR(128) NOT NULL,
            start_seconds DOUBLE PRECISION NOT NULL,
            end_seconds DOUBLE PRECISION NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE locations (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            name VARCHAR(255) NOT NULL,
            normalized_name VARCHAR(255) NOT NULL UNIQUE,
            country_code VARCHAR(2),
            latitude DOUBLE PRECISION,
            longitude DOUBLE PRECISION,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE location_mentions (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            location_id UUID NOT NULL REFERENCES locations(id) ON DELETE CASCADE,
            video_id UUID NOT NULL REFERENCES videos(id) ON DELETE CASCADE,
            chunk_id UUID NOT NULL REFERENCES transcript_chunks(id) ON DELETE CASCADE,
            mention_text VARCHAR(255) NOT NULL,
            start_seconds DOUBLE PRECISION NOT NULL,
            end_seconds DOUBLE PRECISION NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE recommendations (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            source_video_id UUID REFERENCES videos(id) ON DELETE CASCADE,
            recommended_video_id UUID REFERENCES videos(id) ON DELETE CASCADE,
            external_video_id VARCHAR(32),
            category VARCHAR(32) NOT NULL,
            reason TEXT NOT NULL,
            score DOUBLE PRECISION NOT NULL,
            features JSONB NOT NULL DEFAULT '{}'::jsonb,
            generated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            clicked_at TIMESTAMPTZ,
            dismissed_at TIMESTAMPTZ
        );

        CREATE TABLE chat_sessions (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            title VARCHAR(255),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE chat_messages (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            chat_session_id UUID NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
            role VARCHAR(32) NOT NULL,
            content TEXT NOT NULL,
            message_metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE retrieval_logs (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            chat_session_id UUID REFERENCES chat_sessions(id) ON DELETE SET NULL,
            message_id UUID REFERENCES chat_messages(id) ON DELETE SET NULL,
            query TEXT NOT NULL,
            intent VARCHAR(64) NOT NULL,
            filters JSONB NOT NULL DEFAULT '{}'::jsonb,
            chunk_id UUID REFERENCES transcript_chunks(id) ON DELETE SET NULL,
            video_id UUID REFERENCES videos(id) ON DELETE SET NULL,
            rank INTEGER,
            semantic_score DOUBLE PRECISION,
            lexical_score DOUBLE PRECISION,
            metadata_score DOUBLE PRECISION,
            watch_score DOUBLE PRECISION,
            final_score DOUBLE PRECISION,
            latency_ms INTEGER,
            clicked_timestamp_seconds DOUBLE PRECISION,
            feedback VARCHAR(32),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );

        CREATE TABLE user_preferences (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            user_id UUID NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
            ranking_weights JSONB NOT NULL DEFAULT '{}'::jsonb,
            chunk_token_size INTEGER NOT NULL DEFAULT 420,
            chunk_overlap_tokens INTEGER NOT NULL DEFAULT 64,
            pii_removal_enabled BOOLEAN NOT NULL DEFAULT false,
            preferred_llm_provider VARCHAR(32) NOT NULL DEFAULT 'gemini',
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );
        """
    )

    op.execute(
        """
        CREATE INDEX ix_channels_handle ON channels(handle);
        CREATE INDEX ix_videos_channel_published ON videos(channel_id, published_at);
        CREATE INDEX ix_videos_title_trgm ON videos USING gin (title gin_trgm_ops);
        CREATE INDEX ix_watch_sessions_user_video_started
            ON watch_sessions(user_id, video_id, started_at DESC);
        CREATE INDEX ix_watch_sessions_user_started ON watch_sessions(user_id, started_at DESC);
        CREATE INDEX ix_transcript_chunks_video_time
            ON transcript_chunks(video_id, start_seconds, end_seconds);
        CREATE INDEX ix_transcript_chunks_search_vector
            ON transcript_chunks USING gin(search_vector);
        CREATE INDEX ix_embeddings_video ON embeddings(video_id);
        CREATE INDEX ix_embeddings_vector_hnsw
            ON embeddings USING hnsw (vector vector_cosine_ops)
            WITH (m = 16, ef_construction = 64);
        CREATE INDEX ix_entities_type_name ON entities(entity_type, normalized_name);
        CREATE INDEX ix_entity_mentions_entity ON entity_mentions(entity_id);
        CREATE INDEX ix_entity_mentions_video_time ON entity_mentions(video_id, start_seconds);
        CREATE INDEX ix_topic_scores_video_score ON topic_scores(video_id, score DESC);
        CREATE INDEX ix_keywords_normalized ON keywords(normalized_keyword);
        CREATE INDEX ix_keywords_video_score ON keywords(video_id, score DESC);
        CREATE INDEX ix_detected_urls_domain ON detected_urls(domain);
        CREATE INDEX ix_book_mentions_book_video ON book_mentions(book_id, video_id);
        CREATE INDEX ix_financial_metrics_name_video ON financial_metrics(metric_name, video_id);
        CREATE INDEX ix_recommendations_user_category
            ON recommendations(user_id, category, score DESC);
        CREATE INDEX ix_chat_messages_session_created
            ON chat_messages(chat_session_id, created_at);
        CREATE INDEX ix_retrieval_logs_user_created
            ON retrieval_logs(user_id, created_at DESC);
        CREATE INDEX ix_retrieval_logs_chunk ON retrieval_logs(chunk_id);
        """
    )

    op.execute(
        """
        INSERT INTO users (id, display_name)
        VALUES ('00000000-0000-0000-0000-000000000001', 'Local User')
        ON CONFLICT (id) DO NOTHING;
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DROP TABLE IF EXISTS user_preferences CASCADE;
        DROP TABLE IF EXISTS retrieval_logs CASCADE;
        DROP TABLE IF EXISTS chat_messages CASCADE;
        DROP TABLE IF EXISTS chat_sessions CASCADE;
        DROP TABLE IF EXISTS recommendations CASCADE;
        DROP TABLE IF EXISTS location_mentions CASCADE;
        DROP TABLE IF EXISTS locations CASCADE;
        DROP TABLE IF EXISTS date_mentions CASCADE;
        DROP TABLE IF EXISTS statistic_mentions CASCADE;
        DROP TABLE IF EXISTS financial_metrics CASCADE;
        DROP TABLE IF EXISTS currency_mentions CASCADE;
        DROP TABLE IF EXISTS currencies CASCADE;
        DROP TABLE IF EXISTS programming_language_mentions CASCADE;
        DROP TABLE IF EXISTS programming_languages CASCADE;
        DROP TABLE IF EXISTS technology_mentions CASCADE;
        DROP TABLE IF EXISTS technologies CASCADE;
        DROP TABLE IF EXISTS product_mentions CASCADE;
        DROP TABLE IF EXISTS products CASCADE;
        DROP TABLE IF EXISTS framework_mentions CASCADE;
        DROP TABLE IF EXISTS frameworks CASCADE;
        DROP TABLE IF EXISTS book_mentions CASCADE;
        DROP TABLE IF EXISTS books CASCADE;
        DROP TABLE IF EXISTS detected_urls CASCADE;
        DROP TABLE IF EXISTS keywords CASCADE;
        DROP TABLE IF EXISTS topic_scores CASCADE;
        DROP TABLE IF EXISTS topics CASCADE;
        DROP TABLE IF EXISTS entity_mentions CASCADE;
        DROP TABLE IF EXISTS entities CASCADE;
        DROP TABLE IF EXISTS embeddings CASCADE;
        DROP TABLE IF EXISTS transcript_chunks CASCADE;
        DROP TABLE IF EXISTS transcripts CASCADE;
        DROP TABLE IF EXISTS watch_sessions CASCADE;
        DROP TABLE IF EXISTS videos CASCADE;
        DROP TABLE IF EXISTS channels CASCADE;
        DROP TABLE IF EXISTS users CASCADE;
        """
    )
