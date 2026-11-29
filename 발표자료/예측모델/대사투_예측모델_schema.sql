-- 대사투 예측 모델(예산·방문객·경제효과) — Supabase 표와 계산 뷰
-- 엑셀 `대사투_예측모델_v2.xlsx`를 DB로 옮긴 것이에요. schema.sql과 별개로 실행해도 돼요.
-- 실행 순서: forecast_schema.sql → forecast_seed.sql
--
-- 표 7개
--   forecast_scenarios      보수·기본·낙관
--   forecast_input_defs     입력값 이름·단위·라벨·근거   /  forecast_input_values  시나리오별 값
--   forecast_budget_defs    예산 고정 항목 이름·구분·근거 /  forecast_budget_values 시나리오별 금액(만원)
--   forecast_comparisons    비교 축제 실적 (치맥·떡볶이 등)
--   forecast_evidence       차별화 3항목 단가 근거 사례
-- 뷰 1개
--   forecast_results        시나리오별 예산·경제효과 계산 결과 (엑셀 요약 시트와 같은 값)
--
-- 공개 범위: 예측 입력에 팀 가정이 섞여 있어 기본은 비공개(anon 읽기 없음)예요.
--   발표 페이지에서 읽게 하려면 맨 아래 주석의 "공개 읽기" 블록을 풀어 실행하세요.

create table if not exists public.forecast_scenarios (
  id         text primary key,
  name       text not null,
  sort_order int  not null
);

create table if not exists public.forecast_input_defs (
  key        text primary key,
  group_name text not null,
  label      text not null,
  unit       text,
  label_type text check (label_type in ('확인', '추정', '가정')),
  source     text,
  sort_order int  not null
);

create table if not exists public.forecast_input_values (
  key      text not null references public.forecast_input_defs(key) on delete cascade,
  scenario text not null references public.forecast_scenarios(id)  on delete cascade,
  value    numeric not null,
  primary key (key, scenario)
);

create table if not exists public.forecast_budget_defs (
  code       text primary key,
  name       text not null,
  category   text not null check (category in ('운영필수', '핵심프로그램', '차별화')),
  label_type text,           -- '확인', '가정', '확인/가정' 등
  source     text,
  sort_order int  not null
);

create table if not exists public.forecast_budget_values (
  code       text not null references public.forecast_budget_defs(code) on delete cascade,
  scenario   text not null references public.forecast_scenarios(id)     on delete cascade,
  amount_man numeric not null,   -- 만원
  primary key (code, scenario)
);

create table if not exists public.forecast_comparisons (
  id         bigint generated always as identity primary key,
  festival   text    not null,
  year       int     not null,
  visitors   numeric,
  budget_eok numeric,            -- 총사업비(억원)
  public_eok numeric,            -- 공공 재원(억원), 모르면 null
  per_capita_won numeric generated always as (
    case when visitors > 0 and budget_eok is not null then budget_eok * 100000000 / visitors end
  ) stored,
  public_ratio numeric generated always as (
    case when budget_eok > 0 and public_eok is not null then public_eok / budget_eok end
  ) stored,
  note       text,
  source     text,
  sort_order int not null
);

create table if not exists public.forecast_evidence (
  id          bigint generated always as identity primary key,
  item        text not null,     -- 홍보 / 웹앱 / 콘텐츠
  case_name   text not null,
  amount_man  numeric,           -- 만원, 미확인이면 null
  amount_note text,
  note        text,
  grade       text,
  sort_order  int not null
);

-- ---------------------------------------------------------------------------
-- 계산 뷰: 입력·예산 값을 읽어 시나리오별 결과를 계산해요 (엑셀 예산·경제효과 시트와 같은 식).
-- 값을 바꾸고 싶으면 forecast_input_values / forecast_budget_values를 고치면 돼요.
-- security_invoker: 뷰를 읽는 사람의 권한으로 표를 읽어서, 표가 비공개면 뷰도 비공개예요.
-- ---------------------------------------------------------------------------
create or replace view public.forecast_results
with (security_invoker = true) as
with p as (
  select
    scenario,
    max(case when key = 'visitors'            then value end) as visitors,
    max(case when key = 'event_days'          then value end) as event_days,
    max(case when key = 'outsider_ratio'      then value end) as outsider_ratio,
    max(case when key = 'overnight_ratio'     then value end) as overnight_ratio,
    max(case when key = 'outsider_day_spend'  then value end) as outsider_day_spend,
    max(case when key = 'outsider_night_spend' then value end) as outsider_night_spend,
    max(case when key = 'citizen_spend'       then value end) as citizen_spend,
    max(case when key = 'citizen_net_ratio'   then value end) as citizen_net_ratio,
    max(case when key = 'multiplier_national' then value end) as multiplier_national,
    max(case when key = 'multiplier_daegu'    then value end) as multiplier_daegu,
    max(case when key = 'va_coef_daegu'       then value end) as va_coef_daegu,
    max(case when key = 'jobs_coef_daegu'     then value end) as jobs_coef_daegu,
    max(case when key = 'daily_per_staff'     then value end) as daily_per_staff,
    max(case when key = 'staff_day_cost'      then value end) as staff_day_cost,
    max(case when key = 'daily_per_booth'     then value end) as daily_per_booth,
    max(case when key = 'booth_cost'          then value end) as booth_cost,
    max(case when key = 'cleaning_won'        then value end) as cleaning_won,
    max(case when key = 'contingency_ratio'   then value end) as contingency_ratio,
    max(case when key = 'min_booths'          then value end) as min_booths,
    max(case when key = 'daily_per_toilet'    then value end) as daily_per_toilet,
    max(case when key = 'toilet_day_cost'     then value end) as toilet_day_cost,
    max(case when key = 'benefit_cost'        then value end) as benefit_cost,
    max(case when key = 'benefit_payout'      then value end) as benefit_payout,
    max(case when key = 'peak_ratio'          then value end) as peak_ratio,
    max(case when key = 'sponsor_ratio'       then value end) as sponsor_ratio
  from public.forecast_input_values
  group by scenario
),
b as (
  select
    v.scenario,
    sum(case when d.category = '운영필수'     then v.amount_man else 0 end) as ops_fixed,
    sum(case when d.category = '핵심프로그램' then v.amount_man else 0 end) as core,
    sum(case when d.category = '차별화'       then v.amount_man else 0 end) as diff
  from public.forecast_budget_values v
  join public.forecast_budget_defs d on d.code = v.code
  group by v.scenario
),
c1 as (
  select p.*, b.ops_fixed, b.core, b.diff, p.visitors / p.event_days as daily
  from p join b on b.scenario = p.scenario
),
c2 as (
  select c1.*,
    ceil(daily / daily_per_staff)                         as staff,
    greatest(min_booths, round(daily / daily_per_booth))  as booths,
    ceil(daily / daily_per_toilet)                        as toilets
  from c1
),
c3 as (
  select c2.*,
    staff * event_days * staff_day_cost                                 as v_staff,
    visitors * cleaning_won / 10000                                     as v_cleaning,
    booths * booth_cost                                                 as v_booth,
    toilets * event_days * toilet_day_cost                              as v_toilet,
    visitors * outsider_ratio * overnight_ratio * benefit_payout * benefit_cost as v_benefit
  from c2
),
c4 as (
  select c3.*,
    v_staff + v_cleaning + v_booth + v_toilet + v_benefit as variable_cost,
    ops_fixed + core + diff + v_staff + v_cleaning + v_booth + v_toilet + v_benefit as subtotal
  from c3
),
c5 as (
  select c4.*,
    subtotal * (1 + contingency_ratio)                                              as total_man,
    (ops_fixed + core + variable_cost) * (1 + contingency_ratio)                    as ops_total_man,
    visitors * outsider_ratio                                                       as outsiders,
    visitors - visitors * outsider_ratio                                            as citizens,
    outsider_day_spend * (1 - overnight_ratio) + outsider_night_spend * overnight_ratio as outsider_spend_per
  from c4
),
c6 as (
  select c5.*,
    outsiders * outsider_spend_per / 10000                  as outsider_spend_eok,
    citizens * citizen_spend * citizen_net_ratio / 10000    as citizen_spend_eok
  from c5
),
c7 as (
  select c6.*, outsider_spend_eok + citizen_spend_eok as direct_spend_eok from c6
)
select
  c7.scenario,
  s.name                                                   as scenario_name,
  visitors,
  round(total_man / 10000, 2)                              as total_budget_eok,
  round(ops_total_man / 10000, 2)                          as ops_budget_eok,
  round(total_man / 10000 * (1 - sponsor_ratio), 2)        as public_funding_eok,
  round(total_man / 10000 * sponsor_ratio, 2)              as sponsor_eok,
  round(total_man * 10000 / visitors, 0)                   as budget_per_visitor_won,
  round(ops_total_man * 10000 / visitors, 0)               as ops_per_visitor_won,
  round(diff * (1 + contingency_ratio) / total_man, 3)     as diff_share,
  booths,
  staff                                                    as paid_staff,
  toilets,
  round(daily * peak_ratio, 0)                             as peak_people,
  round(direct_spend_eok, 2)                               as direct_spend_eok,
  round(direct_spend_eok * multiplier_daegu, 2)            as production_daegu_eok,
  round(direct_spend_eok * multiplier_national, 2)         as production_national_eok,
  round(direct_spend_eok * va_coef_daegu, 2)               as value_added_daegu_eok,
  round(direct_spend_eok * jobs_coef_daegu, 1)             as jobs_daegu
from c7
join public.forecast_scenarios s on s.id = c7.scenario
order by s.sort_order;

-- ---------------------------------------------------------------------------
-- 권한: 서버(service_role)와 로그인한 편집자만 쓰고 읽어요. anon(방문자)은 못 읽어요.
-- ---------------------------------------------------------------------------
grant usage on schema public to anon, authenticated, service_role;

do $$
declare
  t text;
begin
  foreach t in array array[
    'forecast_scenarios', 'forecast_input_defs', 'forecast_input_values',
    'forecast_budget_defs', 'forecast_budget_values',
    'forecast_comparisons', 'forecast_evidence'
  ]
  loop
    execute format('revoke all on public.%I from anon, authenticated', t);
    execute format('grant select, insert, update, delete on public.%I to service_role', t);
    execute format('alter table public.%I enable row level security', t);
  end loop;
end
$$;

revoke all on public.forecast_results from anon, authenticated;
grant select on public.forecast_results to service_role;

-- ---------------------------------------------------------------------------
-- (선택) 공개 읽기: 발표 페이지에서 익명으로 읽게 하려면 아래 주석을 풀고 실행하세요.
-- 팀 가정이 섞인 값이 공개되니, 공개해도 되는지 먼저 확인하세요.
-- ---------------------------------------------------------------------------
-- do $$
-- declare t text;
-- begin
--   foreach t in array array[
--     'forecast_scenarios', 'forecast_input_defs', 'forecast_input_values',
--     'forecast_budget_defs', 'forecast_budget_values',
--     'forecast_comparisons', 'forecast_evidence'
--   ] loop
--     execute format('grant select on public.%I to anon, authenticated', t);
--     execute format('drop policy if exists "public read" on public.%I', t);
--     execute format('create policy "public read" on public.%I for select to anon, authenticated using (true)', t);
--   end loop;
-- end $$;
-- grant select on public.forecast_results to anon, authenticated;
