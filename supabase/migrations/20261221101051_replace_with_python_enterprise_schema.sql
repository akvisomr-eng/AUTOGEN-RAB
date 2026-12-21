-- =====================================================================
-- AUTOGEN-RAB — ganti total skema aplikasi React lama dengan skema
-- Python enterprise (interior-autogen) di workspace ini.
--
-- Diputuskan pemilik proyek pada 2026-12-21: "ganti semua file baik
-- yang ada di github dan supabase dengan kerjaan kita disini".
-- Tabel lama (React): projects, rab_sections, rab_items, price_library,
-- ahsp_templates, ahsp_components, import_batches, design_projects,
-- design_walls, design_rooms, design_openings — di-drop CASCADE.
--
-- Skema baru (7 tabel, semua di public):
--   projects          proyek + total RAB (6 proyek demo terverifikasi)
--   rab_items         item RAB per proyek per disiplin (459 item)
--   price_library     harga bahan/upah dari spec/rates/*.json (224 baris)
--   ahsp_templates    work_items AHSP dari spec/rates/*.json (117 baris)
--   ahsp_components   komponen bahan/upah tiap AHSP (koefisien)
--   modules_catalog   10 modul disiplin Python (INFO tiap modul)
--   model3d_runs      ringkasan model 3D (stats + preset kamera)
--   sync_log          log sinkronisasi workspace -> Supabase
--
-- RLS aktif di semua tabel dengan kebijakan permisif anon+authenticated
-- (setara mode demo sebelumnya). KETATKAN SEBELUM PRODUKSI, mis.
-- menjadi owner_id = auth.uid(). Kunci service_role JANGAN pernah
-- ditaruh di repo/klien; sinkronisasi memakai kunci publishable/anon.
-- =====================================================================

drop table if exists public.design_openings cascade;
drop table if exists public.design_rooms cascade;
drop table if exists public.design_walls cascade;
drop table if exists public.design_projects cascade;
drop table if exists public.import_batches cascade;
drop table if exists public.ahsp_components cascade;
drop table if exists public.rab_items cascade;
drop table if exists public.rab_sections cascade;
drop table if exists public.ahsp_templates cascade;
drop table if exists public.price_library cascade;
drop table if exists public.projects cascade;

create extension if not exists pgcrypto;

-- ---------------------------------------------------------------------
create table public.projects (
    id             uuid primary key default gen_random_uuid(),
    slug           text not null unique,
    code           text,
    name           text not null,
    client         text,
    location       text,
    notes          text,
    status         text not null default 'selesai',
    modules        jsonb not null default '[]'::jsonb,
    cost_policy    jsonb not null default '{}'::jsonb,
    subtotal       numeric(20,2),
    overhead       numeric(20,2),
    contingency    numeric(20,2),
    ppn            numeric(20,2),
    grand_total    numeric(20,2),
    item_count     integer not null default 0,
    element_count  integer,
    source         text not null default 'python-enterprise:interior-autogen',
    created_at     timestamptz not null default now(),
    updated_at     timestamptz not null default now()
);
comment on table public.projects is 'Proyek AutoGen RAB (Python enterprise) + total RAB 4-6 disiplin.';

create table public.rab_items (
    id             uuid primary key default gen_random_uuid(),
    project_id     uuid not null references public.projects(id) on delete cascade,
    order_index    integer not null default 0,
    discipline     text,
    group_code     text,
    group_name     text,
    code           text,
    description    text not null,
    unit           text,
    qty            numeric(20,4),
    qty_base       numeric(20,4),
    waste_pct      numeric(10,3),
    unit_price     numeric(20,2),
    amount         numeric(20,2),
    ahsp_ref       text,
    element_id     text,
    room           text,
    level          text,
    source_kind    text,
    note           text,
    metadata       jsonb not null default '{}'::jsonb,
    created_at     timestamptz not null default now()
);
create index rab_items_project_idx on public.rab_items(project_id, order_index);
create index rab_items_discipline_idx on public.rab_items(discipline);
create index rab_items_code_idx on public.rab_items(code);
comment on table public.rab_items is 'Item RAB hasil hitung Python per proyek; metadata = item mentah apa adanya.';

create table public.price_library (
    id             uuid primary key default gen_random_uuid(),
    ratebook_id    text not null,
    discipline     text,
    code           text not null,
    name           text not null,
    unit           text,
    price          numeric(20,2) not null,
    category       text not null check (category in ('Bahan', 'Upah', 'Alat')),
    region         text,
    source         text,
    created_at     timestamptz not null default now(),
    unique (ratebook_id, code)
);
create index price_library_category_idx on public.price_library(category);
comment on table public.price_library is 'Pustaka harga Jawa Timur dari spec/rates/ahsp-*.json (bahan Mxx, upah Lxx).';

create table public.ahsp_templates (
    id             uuid primary key default gen_random_uuid(),
    ratebook_id    text not null,
    discipline     text,
    code           text not null,
    name           text not null,
    unit           text,
    group_code     text,
    group_name     text,
    ahsp_ref       text,
    markup_pct     numeric(10,3),
    created_at     timestamptz not null default now(),
    unique (ratebook_id, code)
);
create index ahsp_templates_ratebook_idx on public.ahsp_templates(ratebook_id);
comment on table public.ahsp_templates is 'Template AHSP (work_items) per ratebook disiplin.';

create table public.ahsp_components (
    id             uuid primary key default gen_random_uuid(),
    template_id    uuid not null references public.ahsp_templates(id) on delete cascade,
    ref_code       text not null,
    component_kind text not null default 'Bahan',
    coef           numeric(20,6) not null,
    ref_name       text,
    ref_unit       text,
    price_snapshot numeric(20,2),
    created_at     timestamptz not null default now()
);
create index ahsp_components_template_idx on public.ahsp_components(template_id);
comment on table public.ahsp_components is 'Komponen AHSP: koefisien per 1 satuan pekerjaan + snapshot harga saat sinkron.';

create table public.modules_catalog (
    kind           text primary key,
    label          text not null,
    description    text,
    icon           text,
    discipline_group text,
    version        text,
    outputs        jsonb not null default '[]'::jsonb,
    provides       jsonb not null default '{}'::jsonb,
    requires       jsonb not null default '[]'::jsonb,
    created_at     timestamptz not null default now()
);
comment on table public.modules_catalog is 'Katalog 10 modul disiplin Python (autogen.modules.* INFO).';

create table public.model3d_runs (
    id             uuid primary key default gen_random_uuid(),
    project_id     uuid references public.projects(id) on delete set null,
    project_slug   text,
    name           text not null,
    stats          jsonb not null default '{}'::jsonb,
    cameras        jsonb not null default '[]'::jsonb,
    files          jsonb not null default '{}'::jsonb,
    notes          text,
    created_at     timestamptz not null default now()
);
comment on table public.model3d_runs is 'Ringkasan model 3D + preset kamera; geometri penuh tetap sebagai berkas di repo (hasil/3d).';

create table public.sync_log (
    id             uuid primary key default gen_random_uuid(),
    source         text not null default 'tools/sync_supabase.py',
    project_slug   text,
    item_count     integer,
    grand_total    numeric(20,2),
    status         text not null default 'ok',
    detail         jsonb not null default '{}'::jsonb,
    created_at     timestamptz not null default now()
);
comment on table public.sync_log is 'Log setiap sinkronisasi workspace Python -> Supabase.';

-- ---------------------------------------------------------------------
-- RLS: aktif + kebijakan permisif anon/authenticated (mode demo).
-- Ketatkan sebelum produksi.
do $$
declare
    t text;
begin
    foreach t in array array[
        'projects', 'rab_items', 'price_library', 'ahsp_templates',
        'ahsp_components', 'modules_catalog', 'model3d_runs', 'sync_log'
    ]
    loop
        execute format('alter table public.%I enable row level security', t);
        execute format(
            'create policy %I on public.%I for all to anon, authenticated using (true) with check (true)',
            t || '_demo_all', t);
    end loop;
end $$;
