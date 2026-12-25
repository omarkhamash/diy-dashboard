-- Run this once in Supabase: SQL Editor, New query, paste, Run.
-- Each user has one row, and the rules let a user reach only that row.

create table public.dashboards (
  user_id uuid primary key references auth.users (id) on delete cascade,
  done jsonb not null default '[]' check (octet_length(done::text) < 50000),
  projects jsonb not null default '[]' check (octet_length(projects::text) < 500000)
);

alter table public.dashboards enable row level security;

revoke all on public.dashboards from anon, authenticated;
grant select, insert, update on public.dashboards to authenticated;

create policy "Users read their own row" on public.dashboards
  for select to authenticated using ((select auth.uid()) = user_id);

create policy "Users add their own row" on public.dashboards
  for insert to authenticated with check ((select auth.uid()) = user_id);

create policy "Users change their own row" on public.dashboards
  for update to authenticated
  using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);
