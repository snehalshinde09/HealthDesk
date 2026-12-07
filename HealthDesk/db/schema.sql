-- Runs automatically the first time the Docker volume is created.
-- To re-run after editing:  docker compose down -v && docker compose up -d

create extension if not exists vector;

-- ---------------------------------------------------------------------------
-- Retrieval corpus. One row per CHUNK, not per document. The reference
-- implementation stored whole documents, which means a 600-word source becomes
-- a single vector and cannot represent its own subtopics.
-- ---------------------------------------------------------------------------
create table if not exists chunks (
  chunk_id     text primary key,
  doc_id       text not null,
  doc_title    text not null,
  section      text not null,
  text         text not null,
  source_name  text,
  source_url   text,
  topic        text,
  priority     text,
  embedding    vector(384),          -- all-MiniLM-L6-v2 output dimension
  created_at   timestamptz default now()
);

create index if not exists chunks_doc_id_idx on chunks (doc_id);

-- Full-text search column for the sparse half of hybrid retrieval, so BM25-like
-- ranking happens in the database instead of only in the Python harness.
alter table chunks
  add column if not exists tsv tsvector
  generated always as (to_tsvector('english', doc_title || ' ' || section || ' ' || text)) stored;

create index if not exists chunks_tsv_idx on chunks using gin (tsv);

-- ---------------------------------------------------------------------------
-- Vector index. Commented out deliberately.
--
-- An IVFFlat index is APPROXIMATE: it can miss the true nearest neighbour.
-- Below a few thousand rows a sequential scan is both faster and exact, so
-- adding this index at 800 chunks makes retrieval worse, not better.
--
-- Enable it only when you can show a latency win, and report the before/after
-- numbers plus any recall loss in your results chapter. `lists` should be
-- roughly sqrt(row_count). Build it AFTER the table is populated.
-- ---------------------------------------------------------------------------
-- create index chunks_embedding_idx on chunks
--   using ivfflat (embedding vector_cosine_ops) with (lists = 30);

-- ---------------------------------------------------------------------------
-- Application tables. Not part of retrieval; these back the product screens.
-- ---------------------------------------------------------------------------
create table if not exists app_users (
  id          uuid primary key default gen_random_uuid(),
  email       text unique not null,
  display_name text,
  created_at  timestamptz default now()
);

create table if not exists conversations (
  id         uuid primary key default gen_random_uuid(),
  user_id    uuid references app_users(id) on delete cascade,
  started_at timestamptz default now()
);

create table if not exists messages (
  id              uuid primary key default gen_random_uuid(),
  conversation_id uuid references conversations(id) on delete cascade,
  role            text not null check (role in ('user', 'assistant')),
  content         text not null,
  -- Logging the retrieval trace makes every answer auditable after the fact.
  -- This is your evidence trail when a reviewer asks "why did it say that".
  retrieved_ids   text[] default '{}',
  retrieval_scores real[] default '{}',
  refused         boolean default false,
  refusal_reason  text,
  latency_ms      integer,
  created_at      timestamptz default now()
);

create index if not exists messages_conversation_idx on messages (conversation_id, created_at);

create table if not exists vitals_log (
  id         uuid primary key default gen_random_uuid(),
  user_id    uuid references app_users(id) on delete cascade,
  recorded_at timestamptz default now(),
  height_cm  real,
  weight_kg  real,
  age_years  integer,
  bmi        real,
  notes      text
);

create table if not exists expiry_items (
  id          uuid primary key default gen_random_uuid(),
  user_id     uuid references app_users(id) on delete cascade,
  name        text not null,
  expires_on  date not null,
  category    text,
  created_at  timestamptz default now()
);

create index if not exists expiry_items_user_date_idx on expiry_items (user_id, expires_on);
