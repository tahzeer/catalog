-- Local authentication.
--
-- Humans sign in with email and password; machines keep API keys. Both resolve
-- to the same principal. The first user created is the owner, and signup closes
-- behind them.

create table users (
  id            uuid primary key,
  email         text not null,
  name          text,
  password_hash text not null,
  created_at    timestamptz not null default now(),
  last_login_at timestamptz
);
create unique index users_email_lower_idx on users (lower(email));

create table sessions (
  id           uuid primary key,
  user_id      uuid not null references users(id) on delete cascade,
  token_hash   bytea not null unique,
  user_agent   text,
  ip           inet,
  created_at   timestamptz not null default now(),
  last_used_at timestamptz,
  expires_at   timestamptz not null
);
create index sessions_user_idx on sessions (user_id);
create index sessions_expiry_idx on sessions (expires_at);
