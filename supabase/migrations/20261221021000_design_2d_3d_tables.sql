-- AUTOGEN-RAB — Desain 2D/3D (dibuat 2026-12-21)
-- Diterapkan ke Supabase aijsrcgibjevyczcuhea via migration "design_2d_3d_tables".
-- Membuat tabel design_* untuk denah 2D (dinding/ruangan/bukaan) yang diekstrusi menjadi 3D,
-- dan memperluas constraint sumber item RAB dengan 'Desain 2D/3D' (hasil QTO desain).
create table if not exists public.design_projects (
  id uuid primary key default gen_random_uuid(),
  project_id uuid references public.projects(id) on delete set null,
  owner_id uuid references auth.users(id) on delete set null,
  name text not null,
  wall_height numeric not null default 3.2,
  roof_type text not null default 'pelana' check (roof_type in ('none','datar','pelana','limas')),
  roof_height numeric not null default 1.5,
  overhang numeric not null default 0.8,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create table if not exists public.design_walls (
  id uuid primary key default gen_random_uuid(),
  design_id uuid not null references public.design_projects(id) on delete cascade,
  x1 numeric not null, y1 numeric not null, x2 numeric not null, y2 numeric not null,
  thickness numeric not null default 0.15, order_index int not null default 0,
  created_at timestamptz not null default now()
);
create table if not exists public.design_rooms (
  id uuid primary key default gen_random_uuid(),
  design_id uuid not null references public.design_projects(id) on delete cascade,
  name text not null, x numeric not null, y numeric not null, w numeric not null, h numeric not null,
  floor_type text not null default 'Keramik', created_at timestamptz not null default now()
);
create table if not exists public.design_openings (
  id uuid primary key default gen_random_uuid(),
  design_id uuid not null references public.design_projects(id) on delete cascade,
  wall_id uuid references public.design_walls(id) on delete cascade,
  opening_type text not null default 'pintu' check (opening_type in ('pintu','jendela')),
  t numeric not null default 0.5, width numeric not null default 0.9,
  height numeric not null default 2.1, sill numeric not null default 0,
  created_at timestamptz not null default now()
);
create index if not exists idx_dw_design on public.design_walls(design_id, order_index);
create index if not exists idx_dr_design on public.design_rooms(design_id);
create index if not exists idx_do_design on public.design_openings(design_id);
drop trigger if exists trg_design_updated on public.design_projects;
create trigger trg_design_updated before update on public.design_projects
  for each row execute function public.set_updated_at();
alter table public.design_projects enable row level security;
alter table public.design_walls enable row level security;
alter table public.design_rooms enable row level security;
alter table public.design_openings enable row level security;
drop policy if exists "demo_all_designs" on public.design_projects;
create policy "demo_all_designs" on public.design_projects for all to anon, authenticated using (true) with check (true);
drop policy if exists "demo_all_dw" on public.design_walls;
create policy "demo_all_dw" on public.design_walls for all to anon, authenticated using (true) with check (true);
drop policy if exists "demo_all_dr" on public.design_rooms;
create policy "demo_all_dr" on public.design_rooms for all to anon, authenticated using (true) with check (true);
drop policy if exists "demo_all_do" on public.design_openings;
create policy "demo_all_do" on public.design_openings for all to anon, authenticated using (true) with check (true);
alter table public.rab_items drop constraint if exists rab_items_source_type_check;
alter table public.rab_items add constraint rab_items_source_type_check
  check (source_type in ('Manual','AHSP','Import Excel','Pustaka Harga','Template BoQ','Desain 2D/3D'));
