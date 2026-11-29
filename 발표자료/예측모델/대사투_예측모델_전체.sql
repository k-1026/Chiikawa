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
-- 대사투 예측 모델 — 시드 데이터 (엑셀 `대사투_예측모델_v2.xlsx`에서 생성)
-- forecast_schema.sql을 먼저 실행한 뒤 실행하세요.
-- ⚠ 실행하면 forecast_* 표 내용을 모두 지우고 아래 내용으로 다시 채워요. (festivals 등 다른 표는 건드리지 않아요)
-- 모든 수치는 언론 기사 기반(B등급) 비교 근거로 만든 예측 범위이며 목표치가 아니에요.
-- label_type: 확인=출처 있는 사실 / 추정=계산 / 가정=팀 가정

begin;

truncate table public.forecast_budget_values, public.forecast_budget_defs,
  public.forecast_input_values, public.forecast_input_defs,
  public.forecast_comparisons, public.forecast_evidence, public.forecast_scenarios;

insert into public.forecast_scenarios (id, name, sort_order) values
  ('low', '보수', 1), ('base', '기본', 2), ('high', '낙관', 3);

insert into public.forecast_input_defs (key, group_name, label, unit, label_type, source, sort_order) values
  ('visitors', '방문·소비', '방문객(3일 합계, 연인원)', '명', '가정', '떡볶이 2022 1일 행사 3만, 치맥 2013 4일 27만. 낙관 12만은 치맥 2013의 약 44%', 1),
  ('event_days', '방문·소비', '개최일수', '일', '확인', '2027.8.20(금)~22(일)', 2),
  ('outsider_ratio', '방문·소비', '외지인 비율(대구 밖 거주)', '%', '가정', '떡볶이 2025 52%, 2026 43%, 구미라면 40.2%, 치맥 2019 22.3%(미열람)', 3),
  ('overnight_ratio', '방문·소비', '외지인 중 1박 이상', '%', '가정', '전국 문화관광축제 숙박률 평균 9.8%', 4),
  ('outsider_day_spend', '방문·소비', '외지인 당일 1인 소비', '만원', '확인', '전국 문화관광축제 외지인 1인당 5만3,951원(한국관광공사 2025)', 5),
  ('outsider_night_spend', '방문·소비', '외지인 1박 1인 소비', '만원', '가정', '하한 대리값: 떡볶이 2026 전체 평균 10.4만원. 당일 방문자를 포함한 평균이라 1박 소비는 이보다 높을 가능성 → 보수적 가정', 6),
  ('citizen_spend', '방문·소비', '시민 1인 소비', '만원', '가정', '보수 0.15=전국 현지인 1,480원, 기본 0.29=떡볶이 업체매출/방문객 약 2,900원(축제장 안 소비). 낙관 1.0은 3일 반복 소비를 가정한 무근거 가정. 치맥 1인당 2.8만원은 외지인 포함 평균이라 시민값으로 쓰지 않음', 7),
  ('citizen_net_ratio', '방문·소비', '시민 소비 순증 인정률', '%', '가정', '축제 없어도 썼을 소비 제외', 8),
  ('multiplier_national', '승수·계수', '생산유발 승수(전국 기준)', '배', '추정', '치맥 2025 684억/323억. 전국 기준', 9),
  ('multiplier_daegu', '승수·계수', '생산유발 승수(대구 기준, 참고)', '배', '가정', '치맥 2026 486억/380억. 치맥 2026 수치 기반 팀 추정(대구 기준 산출 주체·출처 재확인 필요)', 10),
  ('va_coef_national', '승수·계수', '부가가치 계수(전국)', '배', '추정', '치맥 2025 268억/323억', 11),
  ('jobs_coef_national', '승수·계수', '취업유발 계수(전국)', '명/억', '추정', '치맥 2025 654명/323억', 12),
  ('va_coef_daegu', '승수·계수', '부가가치 계수(대구, 참고)', '배', '가정', '치맥 2026 185억/380억', 13),
  ('jobs_coef_daegu', '승수·계수', '취업유발 계수(대구, 참고)', '명/억', '가정', '치맥 2026 565명/380억', 14),
  ('daily_per_staff', '변동비 단가', '일평균 방문객 / 유급 인력 1명', '명', '가정', '치맥 2013 서포터즈 400명/일평균 6.75만=1:170, 유급 절반 가정. 일평균 기준 비례이며 순간 최대 인원 기준 검증은 별도 필요', 15),
  ('staff_day_cost', '변동비 단가', '인력 1인일 단가', '만원', '추정', '진행요원 15만, 안전요원 30만(성남 산출내역서). 인원 구성 진행:안전=2:1 가정 → (15×2+30)/3=20만. 1:2 구성이면 25만', 16),
  ('daily_per_booth', '변동비 단가', '부스 1개당 일 방문객', '명', '추정', '치맥2013 720, 떡볶이 2024 1,380, 2026 1,330 사이', 17),
  ('booth_cost', '변동비 단가', '부스 1개당 비용', '만원', '가정', '3일 합계 기준(가정): 텐트·테이블·의자 약 11만(확인 단가, 기준 일수 미확인)+전기·참가업체 지원 49만(가정)', 18),
  ('cleaning_won', '변동비 단가', '청소·다회용기·위생 1인당', '원', '가정', '다회용기 개당 약 400원(치맥 2026 6천만/15만개) 확인', 19),
  ('contingency_ratio', '변동비 단가', '예비비율', '%', '가정', null, 20),
  ('min_booths', '추가 가정', '최소 부스 수(10미 포장마차+플리마켓)', '개', '가정', '10미 포장마차 10곳 + 소상공인 플리마켓 최소 10부스(3대 핵심 프로그램 최소 구성)', 21),
  ('daily_per_toilet', '추가 가정', '이동식 화장실 1동당 일평균 방문객', '명', '가정', '기존 기획안 비율(약 1:500, 미검증)보다 낮춰 잡은 가정. 법정 기준·견적 확인 필요', 22),
  ('toilet_day_cost', '추가 가정', '이동식 화장실 1동 1일 단가', '만원', '추정', '기존 기획안 12-1 단가(견적 미확인)', 23),
  ('benefit_cost', '추가 가정', '숙박 인증 혜택 단가(대구로페이)', '만원', '가정', '기존 기획안 숙박 인증 혜택 1인 2만원', 24),
  ('benefit_payout', '추가 가정', '숙박 인증 혜택 지급률(1박 외지인 중)', '%', '가정', '1박 체류 목표(1순위) 지원. 신청률은 가정', 25),
  ('peak_ratio', '추가 가정', '순간 최대 인원 / 일 방문객', '비율', '가정', '기존 기획안: 하루 1~2만 중 순간 최대 5천~8천(약 0.4). 행안부 중점관리 기준 3만 명과 비교용', 26),
  ('sponsor_ratio', '추가 가정', '협찬·민자 재원 비율', '%', '가정', '치맥 2026 민자 약 38%(10/26.3)이나 13회 축제. 기존 기획안 지역축제 민간 후원 약 7%. 첫 개최는 낮게 가정', 27);

insert into public.forecast_input_values (key, scenario, value) values
  ('visitors', 'low', 30000),
  ('visitors', 'base', 60000),
  ('visitors', 'high', 120000),
  ('event_days', 'low', 3),
  ('event_days', 'base', 3),
  ('event_days', 'high', 3),
  ('outsider_ratio', 'low', 0.25),
  ('outsider_ratio', 'base', 0.4),
  ('outsider_ratio', 'high', 0.5),
  ('overnight_ratio', 'low', 0.05),
  ('overnight_ratio', 'base', 0.1),
  ('overnight_ratio', 'high', 0.2),
  ('outsider_day_spend', 'low', 5.4),
  ('outsider_day_spend', 'base', 5.4),
  ('outsider_day_spend', 'high', 5.4),
  ('outsider_night_spend', 'low', 10.4),
  ('outsider_night_spend', 'base', 10.4),
  ('outsider_night_spend', 'high', 10.4),
  ('citizen_spend', 'low', 0.15),
  ('citizen_spend', 'base', 0.29),
  ('citizen_spend', 'high', 1),
  ('citizen_net_ratio', 'low', 0.3),
  ('citizen_net_ratio', 'base', 0.5),
  ('citizen_net_ratio', 'high', 1),
  ('multiplier_national', 'low', 2.12),
  ('multiplier_national', 'base', 2.12),
  ('multiplier_national', 'high', 2.12),
  ('multiplier_daegu', 'low', 1.28),
  ('multiplier_daegu', 'base', 1.28),
  ('multiplier_daegu', 'high', 1.28),
  ('va_coef_national', 'low', 0.83),
  ('va_coef_national', 'base', 0.83),
  ('va_coef_national', 'high', 0.83),
  ('jobs_coef_national', 'low', 2.02),
  ('jobs_coef_national', 'base', 2.02),
  ('jobs_coef_national', 'high', 2.02),
  ('va_coef_daegu', 'low', 0.49),
  ('va_coef_daegu', 'base', 0.49),
  ('va_coef_daegu', 'high', 0.49),
  ('jobs_coef_daegu', 'low', 1.49),
  ('jobs_coef_daegu', 'base', 1.49),
  ('jobs_coef_daegu', 'high', 1.49),
  ('daily_per_staff', 'low', 340),
  ('daily_per_staff', 'base', 340),
  ('daily_per_staff', 'high', 340),
  ('staff_day_cost', 'low', 20),
  ('staff_day_cost', 'base', 20),
  ('staff_day_cost', 'high', 20),
  ('daily_per_booth', 'low', 1000),
  ('daily_per_booth', 'base', 1000),
  ('daily_per_booth', 'high', 1000),
  ('booth_cost', 'low', 60),
  ('booth_cost', 'base', 60),
  ('booth_cost', 'high', 60),
  ('cleaning_won', 'low', 500),
  ('cleaning_won', 'base', 500),
  ('cleaning_won', 'high', 500),
  ('contingency_ratio', 'low', 0.1),
  ('contingency_ratio', 'base', 0.1),
  ('contingency_ratio', 'high', 0.1),
  ('min_booths', 'low', 20),
  ('min_booths', 'base', 20),
  ('min_booths', 'high', 20),
  ('daily_per_toilet', 'low', 1000),
  ('daily_per_toilet', 'base', 1000),
  ('daily_per_toilet', 'high', 1000),
  ('toilet_day_cost', 'low', 20),
  ('toilet_day_cost', 'base', 20),
  ('toilet_day_cost', 'high', 20),
  ('benefit_cost', 'low', 2),
  ('benefit_cost', 'base', 2),
  ('benefit_cost', 'high', 2),
  ('benefit_payout', 'low', 0.5),
  ('benefit_payout', 'base', 0.5),
  ('benefit_payout', 'high', 0.5),
  ('peak_ratio', 'low', 0.4),
  ('peak_ratio', 'base', 0.4),
  ('peak_ratio', 'high', 0.4),
  ('sponsor_ratio', 'low', 0),
  ('sponsor_ratio', 'base', 0.1),
  ('sponsor_ratio', 'high', 0.2);

insert into public.forecast_budget_defs (code, name, category, label_type, source, sort_order) values
  ('F1', '무대·음향·조명·텐트 3일', '운영필수', '확인]/[가정', '논산 곶감축제 3일 4,000만(11×7m, 30kW) 확인. 기본·낙관은 규모 가정', 1),
  ('F2', '대행·인허가·보험·정산', '운영필수', '가정', '참고: 하남 대행·안전 1.4억, 김홍도축제 2.85억(포함 범위 미열람)', 2),
  ('F6', '경제효과·만족도 조사', '운영필수', '확인', '북구 조사 용역 약 1천만원', 3),
  ('F7', '안전점검·응급', '운영필수', '가정', '근거 없음', 4),
  ('F8', '폭염 대응(그늘막·냉방쉼터·급수)', '운영필수', '가정', '8월 말 개최 필수 대응. 기존 기획안 3,000만(기본, 견적 미확인) 참고해 규모 조정', 5),
  ('P1', '토론대회 상금·사례비·예선·말손님 교통', '핵심프로그램', '가정', '3대 핵심 프로그램(토론대회). 기존 기획안 12-1 대회 항목(상금·사례비·예선·교통, 견적 미확인) 참고', 6),
  ('F3', '웹앱', '차별화', '가정', '직접 근거 못 찾음(축제 웹앱 용역 단가 검색 결과 없음). 상한 참고: 문화 관련 홈페이지 구축 용역 배정예산 1.5억(2025, 풀 홈페이지라 우리 웹앱보다 큼). 나라장터 ''축제 앱'' 낙찰가 확인 필요. → 차별화_근거 시트', 7),
  ('F4', '사투리 콘텐츠·출연', '차별화', '가정', '직접 근거 약함. 참고: 영양 사투리 경연 예산 1,300만(2023, 대회 전체), 인기 트로트 가수 출연료 수천만 원(칼럼, 공식 통계 아님). 토론대회 본체는 P1에 별도 계상. → 차별화_근거 시트', 8),
  ('F5', '사전 홍보', '차별화', '확인]/[가정', '보수=이천인삼건강축제 홍보대행 배정예산 2,500만(2025, 확인). 기본=2,500만+타지역 온라인 광고 1,500만(가정). 낙관=2,500만+SNS 채널 운영 3,200만(홍성군 추정가 기준)+타지역 광고 2,500만(가정). → 차별화_근거 시트', 9);

insert into public.forecast_budget_values (code, scenario, amount_man) values
  ('F1', 'low', 4000),
  ('F1', 'base', 6000),
  ('F1', 'high', 10000),
  ('F2', 'low', 5000),
  ('F2', 'base', 8000),
  ('F2', 'high', 12000),
  ('F6', 'low', 1000),
  ('F6', 'base', 1000),
  ('F6', 'high', 1000),
  ('F7', 'low', 1000),
  ('F7', 'base', 1500),
  ('F7', 'high', 2500),
  ('F8', 'low', 1000),
  ('F8', 'base', 2000),
  ('F8', 'high', 3500),
  ('P1', 'low', 3000),
  ('P1', 'base', 5000),
  ('P1', 'high', 7000),
  ('F3', 'low', 3000),
  ('F3', 'base', 5000),
  ('F3', 'high', 8000),
  ('F4', 'low', 3000),
  ('F4', 'base', 6000),
  ('F4', 'high', 12000),
  ('F5', 'low', 2500),
  ('F5', 'base', 4000),
  ('F5', 'high', 8000);

insert into public.forecast_comparisons (festival, year, visitors, budget_eok, public_eok, note, source, sort_order) values
  ('치맥', 2013, 270000, 4.07, 0.05, '공식 27만, 영남일보 2014는 전년 30만, 40만 이상은 미확인. 시비 0.05억', 'chimacfestival.com/page/info_history.php; yeongnam.com 20150429.010160746080001', 1),
  ('치맥', 2014, 620000, 8, 1.5, '영남일보 60만 / korea.net 62만으로 불일치 → 62만 사용. 시비 1.5억', 'dpi.re.kr 대구치맥페스티벌 발전방안(2015)', 2),
  ('치맥', 2015, 880000, 10, 5, '시비 5억', 'dpi.re.kr 대구치맥페스티벌 발전방안(2015)', 3),
  ('치맥', 2026, 1500000, 26.3, 16.3, '시비 13.4+기금 2.9+민자 10, 계획 기준. 보조금 13.8억. ※ 기사 요약본에는 총사업비 약 21억으로 달라 불일치, 원문 확인 필요', 'dkilbo.com idxno=546199; imaeil 2026-11-02', 4),
  ('떡볶이', 2022, 30000, 0.5, null, '1일, 첫 오프라인', 'imaeil.com/page/view/2025110211505700398', 5),
  ('떡볶이', 2024, 130000, null, null, '2일. 총사업비 미확인(약 5억 역산 [추정])', 'imaeil 20240504; skbnews 31095', 6),
  ('떡볶이', 2025, 330000, 8, 8, '시비 2억+구비 6억. 외지 52%, 1인당 8.34만원', 'idaegu.com idxno=626198; skbnews 31095', 7),
  ('떡볶이', 2026, 310000, 6, null, '국비 1.84억 포함 가정. 외지 43%, 1인당 10.4만원, 추산치', 'buk.daegu.kr juyo_2026.pdf; hankookilbo A2026102609530002478', 8),
  ('동구 막창축제', 2026, 40000, 1.45, null, null, 'imaeil 2026110216052027971', 9),
  ('김홍도축제(대행)', 2026, 130000, 2.85, null, '예상 관람객, 대행 사업비', 'ansanart.com 과업지시서', 10),
  ('전국 문화관광축제 평균', 2025, 230806.45, 17, null, '1,431만명/62개, 축제당 평균 예산 17억(1인당 약 7,400원)', 'yna.co.kr AKR20260530029600030', 11);

insert into public.forecast_evidence (item, case_name, amount_man, amount_note, note, grade, sort_order) values
  ('홍보', '제11회 이천인삼건강축제 홍보대행 용역(2025.7 개찰)', 2500, '배정예산(추정가 2,272.7만)', '축제 1개 홍보대행. 보수안 근거', 'B(입찰정보 집계)', 1),
  ('홍보', '홍성군 문화도시센터 SNS채널 운영 용역', 3181.8, '추정가격(부가세 별도)', '연간 채널 운영. 낙관안 구성요소 참고', 'B(입찰정보 집계)', 2),
  ('홍보', '2025 용인시 관광홍보 SNS 운영 용역', 14727.3, '추정가격', '관광 전체 홍보라 상한 참고만', 'B(입찰정보 집계)', 3),
  ('웹앱', '완주문화재단 문화선도 산업단지 홈페이지 구축 용역(2025)', 15000, '배정예산(추정가 13,636.4만)', '풀 홈페이지. 상한 참고만. 출처 지명이 검색 요약과 불일치 가능성 → 원문 확인', 'B(입찰정보 집계)', 4),
  ('웹앱', '제주도의회·광주시의회 홈페이지 유지보수 용역', null, '3,974~6,809만', '유지보수 금액이라 구축비와 성격 다름', 'B(입찰정보 집계)', 5),
  ('웹앱', '축제 전용 웹앱·앱 구축 단가', null, '미확인', '검색 결과 없음. 나라장터 직접 검색 필요', '—', 6),
  ('콘텐츠', '영양 사투리 경연대회 예산(2023)', 1300, '사업비(상금 20~150만)', '대회 전체 예산. 신청 7명 저조 보도', 'B(언론)', 7),
  ('콘텐츠', '동해 팔도사투리 경연대회 상금 합계(2023)', 490, '상금 합(공고 금액 합산)', '전체 행사 예산은 미확인', 'B(공고)', 8),
  ('콘텐츠', '인기 트로트 가수 출연료', null, '수천만 원(칼럼)', '의견성 기사, 공식 통계 아님', 'C에 가까움(참고)', 9),
  ('콘텐츠', '무등시장 군분로 지역축제 행사용역', 8000, '배정예산(추정가 7,272.7만)', '소규모 시장 축제 운영 규모 참고', 'B(입찰정보 집계)', 10);

commit;
