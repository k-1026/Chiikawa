-- 적재 후 일관성 점검(읽기 전용). verify_after_load.sql 다음에 돌린다.
-- verify_after_load.sql 은 "모두 통과해야 하는" 검사이고, 이 파일은 사람이 확인·정리할 "목록"이다(0건이 목표).
-- 사전 점검(validate_package.py)의 일관성 경고와 같은 내용을 DB 기준으로 본다.
-- 사용: psql "$SUPABASE_DB_URL" -f _common/database/check_consistency.sql
--
--  1  같은 본문인데 다른 원문(패키지)끼리 지역·적용 범위·기준 시점·승인 상태가 다름  → 같은 값으로 맞출 것
--  2  같은 원문 주소가 여러 source_id 로 등록됨                                        → 한 자료는 한 번만 등록
--  3  원문 제목의 지역과 청크 지역이 다른데 적용 범위가 비어 있음                      → 왜 다른지 적을 것
--  4  수치(figure) 청크에 기준 시점이 없음                                              → period_text 채울 것
with
chunk as (
  select c.*, s.title as source_title, s.official_url, s.doc_type,
         regexp_replace(c.text_original, '\s', '', 'g') as text_key
  from kb.knowledge_chunks c join kb.source_documents s using (source_id)
),
same_text as (
  select text_key
  from chunk
  where length(text_key) >= 20
  group by text_key
  having count(distinct source_id) > 1
     and (count(distinct coalesce(region, '')) > 1 or count(distinct coalesce(applies_to, '')) > 1
          or count(distinct coalesce(period_text, '')) > 1 or count(distinct approval_status) > 1)
),
src as (
  select source_id, official_url,
         lower(regexp_replace(regexp_replace(official_url, '^\s*https?://(www\.)?', '', 'i'), '/+$', '')) as url_key
  from kb.source_documents
  where coalesce(official_url, '') <> '' and doc_type <> 'user_authored'
),
region_word(w) as (
  values ('대구'), ('경북'), ('경남'), ('경상'), ('부산'), ('울산'), ('제주'), ('전북'), ('전남'), ('강원'), ('충청'), ('서울'), ('영남'), ('군위')
)
select 1 as ord, '같은 본문인데 지역·적용 범위·기준 시점·승인 상태가 다름' as check_name,
       string_agg(c.chunk_id, ', ' order by c.chunk_id) as items,
       string_agg(distinct format('%s/%s/%s/%s', coalesce(c.region, '-'), coalesce(c.applies_to, '-'),
                                  coalesce(c.period_text, '-'), c.approval_status), ' | ') as detail
from chunk c join same_text t using (text_key)
group by c.text_key
union all
select 2, '같은 원문 주소가 여러 source_id 로 등록됨',
       string_agg(source_id, ', ' order by source_id), min(official_url)
from src
group by url_key
having count(*) > 1
union all
select 3, '원문 제목의 지역과 청크 지역이 다른데 적용 범위가 비어 있음',
       c.chunk_id, format('제목 지역 %s / 지역 칸 %s', string_agg(w.w, '·'), c.region)
from chunk c join region_word w on position(w.w in c.source_title) > 0
where coalesce(c.applies_to, '') = '' and coalesce(c.region, '') <> ''
group by c.chunk_id, c.region
having bool_and(position(w.w in c.region) = 0)
union all
select 4, '수치(figure) 청크에 기준 시점이 없음', chunk_id, short_title
from chunk
where info_type = 'figure' and coalesce(period_text, '') = ''
order by 1, 3;
