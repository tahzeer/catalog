-- Initial schema.
--
-- Rules that are easy to break and expensive to fix:
--   * every row carries account_id, even with one account
--   * published versions are immutable
--   * recovery must be able to fail exhausted jobs, not just requeue them
--   * render_cache cascades with its artifact so a hit can never dangle

create extension if not exists pgcrypto;
create extension if not exists pg_trgm;

-- Tenants ---------------------------------------------------------------

create table accounts (
  id            uuid primary key,
  handle        text not null unique check (handle ~ '^[a-z0-9-]{3,32}$'),
  display_name  text not null,
  created_at    timestamptz not null default now()
);

-- Credentials -----------------------------------------------------------

create table api_keys (
  id           uuid primary key,
  account_id   uuid not null references accounts(id) on delete cascade,
  name         text not null,
  prefix       text not null,
  key_hash     bytea not null unique,
  scopes       text[] not null default '{templates:read,render}',
  expires_at   timestamptz,
  last_used_at timestamptz,
  revoked_at   timestamptz,
  created_at   timestamptz not null default now()
);
create index api_keys_prefix_idx on api_keys (prefix) where revoked_at is null;

-- Registry --------------------------------------------------------------

create table fonts (
  id         uuid primary key,
  family     text not null,
  style      text not null,
  weight     int  not null,
  sha256     bytea not null unique,
  size_bytes int not null,
  source     text,
  license    text not null
);

create table font_sets (
  id         uuid primary key,
  account_id uuid not null references accounts(id) on delete cascade,
  label      text not null,
  created_at timestamptz not null default now()
);

create table font_set_members (
  font_set_id uuid not null references font_sets(id) on delete cascade,
  font_id     uuid not null references fonts(id),
  primary key (font_set_id, font_id)
);

create table templates (
  id          uuid primary key,
  account_id  uuid not null references accounts(id) on delete cascade,
  namespace   text not null,
  slug        text not null,
  title       text not null,
  description text not null default '',
  tags        text[] not null default '{}',
  license     text not null default 'MIT',
  deleted_at  timestamptz,
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now(),
  unique (namespace, slug)
);
create index templates_tags_idx on templates using gin (tags);
create index templates_title_trgm_idx on templates using gin (title gin_trgm_ops);

create table template_versions (
  id                uuid primary key,
  template_id       uuid not null references templates(id) on delete cascade,
  version           text not null,
  status            text not null default 'draft'
                    check (status in ('draft','published','yanked')),
  manifest          jsonb not null,
  schema            jsonb not null,
  sample_data       jsonb not null,
  changelog         text not null default '',
  entry_file        text not null default 'main.typ',
  engine_id         text not null,
  font_set_id       uuid references font_sets(id),
  content_hash      bytea not null,
  blob_key          text not null,
  source_zip_key    text not null,
  source_zip_sha256 bytea not null,
  published_at      timestamptz,
  published_by      uuid references api_keys(id),
  yanked_at         timestamptz,
  created_at        timestamptz not null default now(),
  unique (template_id, version)
);
create index template_versions_published_idx
  on template_versions (template_id, published_at desc);
create index template_versions_hash_idx on template_versions (content_hash);

create table template_channels (
  template_id uuid not null references templates(id) on delete cascade,
  channel     text not null check (channel in ('latest','stable','beta')),
  version_id  uuid not null references template_versions(id),
  updated_at  timestamptz not null default now(),
  primary key (template_id, channel)
);

-- Rendering -------------------------------------------------------------

create table artifacts (
  id              uuid primary key,
  sha256          bytea not null unique,
  storage_key     text not null,
  content_type    text not null,
  size_bytes      int not null,
  page_count      int,
  retention_until timestamptz,
  created_at      timestamptz not null default now()
);

create table batches (
  id                  uuid primary key,
  account_id          uuid not null references accounts(id) on delete cascade,
  template_version_id uuid not null references template_versions(id),
  api_key_id          uuid references api_keys(id),
  format              text not null default 'pdf'
                      check (format in ('pdf','svg','png')),
  options             jsonb not null default '{}',
  status              text not null default 'queued'
                      check (status in ('queued','running','completed','failed','canceled')),
  total               int not null,
  succeeded           int not null default 0,
  failed              int not null default 0,
  archive_artifact_id uuid references artifacts(id) on delete set null,
  idempotency_key     text,
  created_at          timestamptz not null default now(),
  finished_at         timestamptz,
  unique (account_id, idempotency_key)
);

create table renders (
  id                  uuid primary key,
  account_id          uuid not null references accounts(id) on delete cascade,
  batch_id            uuid references batches(id) on delete cascade,
  item_index          int,
  template_version_id uuid not null references template_versions(id),
  api_key_id          uuid references api_keys(id),
  format              text not null default 'pdf'
                      check (format in ('pdf','svg','png')),
  options             jsonb not null default '{}',
  data_hash           bytea not null,
  content_hash        bytea not null,
  idempotency_key     text,
  status              text not null default 'queued'
                      check (status in ('queued','running','succeeded','failed','canceled')),
  error               jsonb,
  artifact_id         uuid references artifacts(id) on delete set null,
  page_count          int,
  duration_ms         int,
  cache_hit           boolean not null default false,
  attempts            int not null default 0,
  heartbeat_at        timestamptz,
  created_at          timestamptz not null default now(),
  started_at          timestamptz,
  finished_at         timestamptz,
  unique (account_id, idempotency_key)
);
create index renders_account_idx on renders (account_id, created_at desc);
create index renders_batch_idx on renders (batch_id, item_index);
create index renders_queue_idx on renders (status, created_at)
  where status in ('queued','running');
create index renders_heartbeat_idx on renders (heartbeat_at)
  where status = 'running';
create index renders_version_idx on renders (template_version_id);

create table render_cache (
  content_hash bytea primary key,
  artifact_id  uuid not null references artifacts(id) on delete cascade,
  created_at   timestamptz not null default now()
);

-- Metering --------------------------------------------------------------

create table usage_events (
  id         uuid primary key,
  account_id uuid not null references accounts(id) on delete cascade,
  kind       text not null check (kind in ('render','batch','publish')),
  quantity   int not null default 1,
  ref_id     uuid,
  meta       jsonb not null default '{}',
  created_at timestamptz not null default now()
);
create index usage_events_account_idx on usage_events (account_id, created_at desc);

-- Audit -----------------------------------------------------------------

create table audit_events (
  id          uuid primary key,
  account_id  uuid not null,
  actor_type  text not null check (actor_type in ('api_key','system')),
  actor_id    uuid,
  action      text not null,
  target_type text,
  target_id   uuid,
  meta        jsonb not null default '{}',
  ip          inet,
  request_id  text,
  created_at  timestamptz not null default now()
);
create index audit_events_account_idx on audit_events (account_id, created_at desc);

-- Seed the single OSS account so ids always have an owner.
insert into accounts (id, handle, display_name)
values ('00000000-0000-7000-8000-000000000001', 'local', 'Local')
on conflict do nothing;
