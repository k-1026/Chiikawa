"""지침 문서 검색이 기존 지침 조각에 kb(조사 근거) 검색 결과를 더하는지 확인한다. DB·AI 호출은 가짜."""
import contextlib
import io
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from kb_pg_v06 import _source_keys, install  # noqa: E402

OLD = {'id': 'o1', 'source': 'D파트v1', 'file': 'D-01_IP규칙검수.md', 'heading': '검수', 'seq': 0,
       'text': '지침 본문', 'score': 0.8}
FOUND = {'chunk_id': 'CHK-K07-A-001', 'short_title': '사투리 데이터 범위', 'text_original': '경상도 전체 단위 자료',
         'source_title': 'AI허브 안내', 'publisher': 'AI허브', 'official_url': 'https://example.test/a',
         'locator': '2쪽', 'region': '경상', 'usable_as_fact': True,
         'warnings': ['RULE-K07-001: 대구 단독 자료가 아님'], 'score': 0.5}
RULE = {'rule_id': 'RULE-K07-006', 'rule_text': '경상도 데이터를 대구 데이터라고 답하지 않는다.'}
UNIT = {'unit_id': 'EMB-BLK-K07-01', 'source_id': 'SRC-K07', 'source_title': 'AI허브 안내', 'block_title': '사투리 데이터 범위',
        'chunk_ids': ['CHK-K07-A-001'], 'usable_as_fact': True, 'warnings': ['RULE-K07-001: 대구 단독 자료가 아님'],
        'embed_text': '사투리 데이터 범위\n경상도 전체 단위 자료', 'similarity': 0.71}
CHUNK = {'chunk_id': 'CHK-K07-A-001', 'region': '경상', 'locator': '2쪽', 'publisher': 'AI허브',
         'official_url': 'https://example.test/a'}


class Rows:
    def __init__(self, rows): self.rows = rows
    def fetchall(self): return self.rows


class FakeStore:
    pg = True

    def __init__(self, found=(FOUND,), rules=(RULE,), kb_error=None, units=()):
        self.found, self.rules, self.kb_error, self.units, self.sql = list(found), list(rules), kb_error, list(units), []

    @contextlib.contextmanager
    def db(self):
        yield self

    def execute(self, sql, params=()):
        self.sql.append((sql, params))
        if 'kb.' in sql and self.kb_error:
            raise self.kb_error
        if 'kb.search_units' in sql:
            return Rows(self.units)
        if 'FROM kb.knowledge_chunks' in sql and 'source_documents' in sql:
            return Rows([getattr(self, 'chunk', CHUNK)])
        if 'kb.search_chunks' in sql:
            return Rows(self.found)
        if 'kb.global_directives' in sql:
            return Rows(self.rules)
        return Rows([OLD])


class KbSearchTest(unittest.TestCase):
    def run_search(self, store):
        rgh = types.ModuleType('rgh')
        rgh.embed_texts = lambda client, texts, kind: [[0.1, 0.2]]
        with mock.patch.dict(sys.modules, {'rgh': rgh}):
            self.assertTrue(install(store))
            return rgh.retrieve(None, '사투리 데이터', 4)

    def test_keeps_guideline_hits_and_adds_research_hits(self):
        hits = self.run_search(FakeStore())
        self.assertEqual([c['id'] for c, _ in hits], ['o1', 'kb:CHK-K07-A-001'])
        chunk, score = hits[1]
        self.assertEqual((chunk['file'], chunk['heading'], score), ('AI허브 안내', '사투리 데이터 범위', 0.5))

    def test_research_hit_carries_region_warning_source_and_rules(self):
        text = self.run_search(FakeStore())[1][0]['text']
        for part in ('조사 자료', '지역: 경상', '확정 사실로 사용: 예', '대구 단독 자료가 아님', '경상도 전체 단위 자료',
                     'AI허브 / https://example.test/a / 2쪽', '경상도 데이터를 대구 데이터라고 답하지 않는다.'):
            self.assertIn(part, text)

    def test_asks_only_approved_rows_and_writes_nothing(self):
        store = FakeStore()
        self.run_search(store)
        search = [s for s, _ in store.sql if 'kb.search_chunks' in s][0]
        self.assertIn('NULL::extensions.vector, false', search)
        for sql, _ in store.sql:
            self.assertTrue(sql.lstrip().upper().startswith('SELECT'), sql)

    def test_no_research_hit_means_no_rule_lookup(self):
        store = FakeStore(found=())
        self.assertEqual([c['id'] for c, _ in self.run_search(store)], ['o1'])
        self.assertFalse([s for s, _ in store.sql if 'global_directives' in s])

    def test_meaning_search_uses_team_embeddings_with_the_same_question_vector(self):
        store = FakeStore(units=(UNIT,))
        hits = self.run_search(store)
        self.assertEqual([c['id'] for c, _ in hits], ['o1', 'kb:EMB-BLK-K07-01'])
        chunk, score = hits[1]
        self.assertEqual((chunk['file'], chunk['heading'], score), ('AI허브 안내', '사투리 데이터 범위', 0.71))
        sql, params = [(s, p) for s, p in store.sql if 'kb.search_units' in s][0]
        self.assertIn('?::extensions.vector, false', sql)
        self.assertEqual(params, ('[0.1,0.2]', 24))  # 같은 자료를 거르려고 넉넉히 받는다(KB_K 3 × 8)
        self.assertFalse([s for s, _ in store.sql if 'kb.search_chunks' in s])  # 뜻 검색이 찾으면 글자 검색은 안 한다

    def test_meaning_hit_carries_region_warning_source_and_rules(self):
        text = self.run_search(FakeStore(units=(UNIT,)))[1][0]['text']
        for part in ('조사 자료', '지역: 경상', '확정 사실로 사용: 예', '대구 단독 자료가 아님', '경상도 전체 단위 자료',
                     'AI허브 / https://example.test/a / 2쪽', '경상도 데이터를 대구 데이터라고 답하지 않는다.'):
            self.assertIn(part, text)

    def test_no_meaning_hit_falls_back_to_text_search(self):
        store = FakeStore(units=())
        self.assertEqual([c['id'] for c, _ in self.run_search(store)], ['o1', 'kb:CHK-K07-A-001'])

    def test_same_source_copied_in_several_packages_takes_one_slot(self):
        def unit(uid, title, cid):
            return dict(UNIT, unit_id=uid, source_title=title, chunk_ids=[cid])
        units = (unit('U1', '경북 청년층 논문(KCI 상세, 『영주어문』 62)', 'C1'),
                 unit('U2', '경북 청년층 논문(KCI 상세, 『영주어문』 62)', 'C2'),
                 unit('U3', '경북 청년층 논문(KCI 논문 상세)', 'C3'),
                 unit('U4', '2025 언어 의식 조사', 'C4'),
                 unit('U5', '', 'C5'),
                 unit('U6', '', 'C6'),
                 unit('U7', '대구 방언 지각 연구', 'C7'))
        hits = self.run_search(FakeStore(units=units))
        self.assertEqual([c['id'] for c, _ in hits], ['o1', 'kb:U1', 'kb:U4', 'kb:U5'])  # 제목 없는 자료는 각각 따로 센다

    def test_too_few_sources_returns_fewer_rather_than_copies(self):
        units = (dict(UNIT, unit_id='U1', source_title='치맥 기사(보도자료)'),
                 dict(UNIT, unit_id='U2', source_title='치맥 기사(언론)'),
                 dict(UNIT, unit_id='U3', source_title='다른 축제'))
        hits = self.run_search(FakeStore(units=units))
        self.assertEqual([c['id'] for c, _ in hits], ['o1', 'kb:U1', 'kb:U3'])

    def test_title_variants_of_the_same_source_are_one(self):
        same = [
            ("국립한글박물관, 개관 10주년 기념 기획특별전 <사투리는 못 참지!> 개최(보도자료)",
             "우리의 삶을 담은 진짜 말, '방언' — 국립한글박물관, 개관 10주년 기념 기획특별전 <사투리는 못 참지!> 개최(보도자료)"),
            ('[데이터로 보는 세상] "의리 지킨데이" 경북 청년 사투리 자부심',
             "[데이터로 보는 세상] '의리 지킨데이' 경북 청년 사투리 자부심"),
            ("창원시의회, '사투리' 보전 제도화 나선다… 개정안 가결", '창원시의회, ‘사투리’ 보전 제도화 나선다… 개정안 가결'),
            ('AI허브 — 한국어 방언 발화(경상도) 데이터 소개 페이지', '한국어 방언 발화(경상도)'),
            ('동남 방언', '동남 방언(새국어생활 제8권 제4호, 1998 겨울)'),
        ]
        for a, b in same:
            self.assertTrue(_source_keys(a, 'x') & _source_keys(b, 'y'), (a, b))
        different = [
            ('대구 10미', '대구10미(味)데이, 함께할 맛집을 찾습니다!'),
            ('local자료조사03 — 개요 (minju_00_개요.md)', '사투리_v02_V4 — 개요 (kimseunghee_00_개요.md)'),
            ('국립한글박물관 소식지 한박웃음 제136호(2024.12.) — 2024년 성과',
             '국립한글박물관 소식지 한박웃음 제146호(2025.10.) — 박물관은 지금'),
            ('', ''),
        ]
        for a, b in different:
            self.assertFalse(_source_keys(a, 'x') & _source_keys(b, 'y'), (a, b))

    def test_hit_shows_why_region_is_what_it_is(self):
        """지역만 보면 어색한 값도 적용 범위·기준 시점·조건·정보 종류·근거 등급이 같이 보여야 한다."""
        rich = dict(CHUNK, region='대구', applies_to='대구 지역 20대 대학생 38명', period_text='2026년 조사',
                    condition_text=None, info_type='figure', source_grade='A')
        for store in (FakeStore(units=(UNIT,)), FakeStore(found=(dict(FOUND, chunk_id=CHUNK['chunk_id']),))):
            store.chunk = rich
            text = self.run_search(store)[1][0]['text']
            for part in ('[적용 범위: 대구 지역 20대 대학생 38명]', '[기준 시점: 2026년 조사]', '[정보 종류: 수치 · 근거 등급: A]'):
                self.assertIn(part, text)
            self.assertNotIn('[조건:', text)  # 빈 칸은 붙이지 않는다

    def test_text_search_also_drops_copies(self):
        found = (dict(FOUND, chunk_id='A1'), dict(FOUND, chunk_id='A2'), dict(FOUND, chunk_id='B1', source_title='다른 자료'))
        store = FakeStore(found=found)
        self.assertEqual([c['id'] for c, _ in self.run_search(store)], ['o1', 'kb:A1', 'kb:B1'])
        self.assertEqual([p for s, p in store.sql if 'kb.search_chunks' in s][0][1], 24)

    def test_kb_failure_keeps_guideline_hits_and_logs_only_error_type(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            hits = self.run_search(FakeStore(kb_error=RuntimeError('secret detail')))
        self.assertEqual([c['id'] for c, _ in hits], ['o1'])
        self.assertIn('RuntimeError', out.getvalue())
        self.assertNotIn('secret detail', out.getvalue())


if __name__ == '__main__':
    unittest.main()
