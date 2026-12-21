-- AUTOGEN-RAB — skema awal (dibuat 2026-12-21)
-- Proyek Supabase: aijsrcgibjevyczcuhea (ap-southeast-1)
create extension if not exists pgcrypto;

create table if not exists public.projects (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid references auth.users(id) on delete set null,
  code text,
  name text not null,
  location text default '',
  client_name text default '',
  funding_source text default '',
  fiscal_year int default 2026,
  status text not null default 'Perencanaan'
    check (status in ('Konsep','Perencanaan','HPS','Penawaran','Pelaksanaan','Selesai','Arsip')),
  target_segment text default 'Kontraktor / Konsultan'
    check (target_segment in ('Kontraktor / Konsultan','Instansi / PPK (HPS)','Mahasiswa / Praktisi','Umum / Pemilik Rumah','Semua')),
  ppn_rate numeric not null default 11,
  service_rate numeric not null default 0,
  contingency_rate numeric not null default 0,
  maker_name text default '',
  checker_name text default '',
  approver_name text default '',
  description text default '',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.rab_sections (
  id uuid primary key default gen_random_uuid(),
  project_id uuid not null references public.projects(id) on delete cascade,
  name text not null,
  order_index int not null default 0,
  created_at timestamptz not null default now()
);

create table if not exists public.rab_items (
  id uuid primary key default gen_random_uuid(),
  project_id uuid not null references public.projects(id) on delete cascade,
  section_id uuid references public.rab_sections(id) on delete set null,
  code text default '',
  description text not null,
  unit text not null default 'ls',
  volume numeric not null default 0,
  unit_price numeric not null default 0,
  amount numeric not null default 0,
  source_type text not null default 'Manual'
    check (source_type in ('Manual','AHSP','Import Excel','Pustaka Harga','Template BoQ')),
  ahsp_template_id uuid references public.ahsp_templates(id) on delete set null,
  notes text default '',
  order_index int not null default 0,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.price_library (
  id uuid primary key default gen_random_uuid(),
  code text unique,
  name text not null,
  unit text not null default 'bh',
  category text not null default 'Bahan' check (category in ('Bahan','Upah','Alat')),
  price numeric not null default 0,
  region text not null default 'Mojokerto / Jatim',
  source text default 'Contoh — dapat diedit',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.ahsp_templates (
  id uuid primary key default gen_random_uuid(),
  code text unique,
  name text not null,
  unit text not null default 'm3',
  division text default 'Umum',
  description text default '',
  created_at timestamptz not null default now()
);

create table if not exists public.ahsp_components (
  id uuid primary key default gen_random_uuid(),
  ahsp_template_id uuid not null references public.ahsp_templates(id) on delete cascade,
  component_type text not null default 'Bahan' check (component_type in ('Bahan','Upah','Alat')),
  name text not null,
  unit text not null default '',
  coefficient numeric not null default 0,
  price_library_id uuid references public.price_library(id) on delete set null,
  unit_price_snapshot numeric not null default 0,
  order_index int not null default 0,
  created_at timestamptz not null default now()
);

create table if not exists public.import_batches (
  id uuid primary key default gen_random_uuid(),
  project_id uuid references public.projects(id) on delete cascade,
  file_name text not null,
  rows_imported int not null default 0,
  mode text default 'BoQ',
  created_at timestamptz not null default now()
);

create index if not exists idx_projects_owner on public.projects(owner_id);
create index if not exists idx_sections_project on public.rab_sections(project_id, order_index);
create index if not exists idx_items_project on public.rab_items(project_id, order_index);
create index if not exists idx_items_section on public.rab_items(section_id);
create index if not exists idx_prices_category on public.price_library(category);
create index if not exists idx_ahsp_comp_template on public.ahsp_components(ahsp_template_id, order_index);

create or replace function public.set_updated_at()
returns trigger language plpgsql as $$
begin new.updated_at = now(); return new; end; $$;

drop trigger if exists trg_projects_updated on public.projects;
create trigger trg_projects_updated before update on public.projects
  for each row execute function public.set_updated_at();
drop trigger if exists trg_items_updated on public.rab_items;
create trigger trg_items_updated before update on public.rab_items
  for each row execute function public.set_updated_at();
drop trigger if exists trg_prices_updated on public.price_library;
create trigger trg_prices_updated before update on public.price_library
  for each row execute function public.set_updated_at();

-- RLS: kebijakan demo MVP (anon + authenticated). KETATKAN sebelum produksi:
-- ganti policy di bawah menjadi owner_id = auth.uid() per pengguna.
alter table public.projects enable row level security;
alter table public.rab_sections enable row level security;
alter table public.rab_items enable row level security;
alter table public.price_library enable row level security;
alter table public.ahsp_templates enable row level security;
alter table public.ahsp_components enable row level security;
alter table public.import_batches enable row level security;

drop policy if exists "demo_all_projects" on public.projects;
create policy "demo_all_projects" on public.projects for all to anon, authenticated using (true) with check (true);
drop policy if exists "demo_all_sections" on public.rab_sections;
create policy "demo_all_sections" on public.rab_sections for all to anon, authenticated using (true) with check (true);
drop policy if exists "demo_all_items" on public.rab_items;
create policy "demo_all_items" on public.rab_items for all to anon, authenticated using (true) with check (true);
drop policy if exists "demo_all_prices" on public.price_library;
create policy "demo_all_prices" on public.price_library for all to anon, authenticated using (true) with check (true);
drop policy if exists "demo_all_ahsp" on public.ahsp_templates;
create policy "demo_all_ahsp" on public.ahsp_templates for all to anon, authenticated using (true) with check (true);
drop policy if exists "demo_all_ahsp_comp" on public.ahsp_components;
create policy "demo_all_ahsp_comp" on public.ahsp_components for all to anon, authenticated using (true) with check (true);
drop policy if exists "demo_all_imports" on public.import_batches;
create policy "demo_all_imports" on public.import_batches for all to anon, authenticated using (true) with check (true);
