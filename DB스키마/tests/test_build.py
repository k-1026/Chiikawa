"""DB스키마/tests/test_build.py — build.py 의 해석 규칙을 작은 예시 문자열로 확인하는 단위 테스트.

무엇을 하는 파일인가
- 코드 블록·표 쪼개기·핵심 장 판단·항목 이어붙이기·취소선·라벨·메타·setext 의심·id 안정성을 확인한다.
- 저장소·git·rgh.py 에 접근하지 않는다(문자열만 쓴다).

실행 (저장소 루트에서)
    python3 -m unittest discover -s "DB스키마/tests"
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import build  # noqa: E402
import spec  # noqa: E402

GP = '세부지침안/A파트v6/A99_예시.md'
RP = 'local 리서치/kimseunghee_99_예시.md'


def guide(text):
    return build.parse_doc(GP, text, 'guideline')


class TestBuild(unittest.TestCase):
    def test_code_block_ignored(self):
        t = '# 제목\n\n```\n# 가짜 제목\n| a | b |\n|---|---|\n| 1 | 2 |\n```\n\n## 2. 확정 값\n\n- 진짜\n'
        r = guide(t)
        self.assertEqual(r['info']['tables'], 0)
        self.assertEqual([i['text'] for i in r['items']], ['- 진짜'])
        self.assertEqual([h[2] for h in build.headings(build.split_lines(t), build.fence_mask(build.split_lines(t)))],
                         ['제목', '2. 확정 값'])

    def test_escaped_pipe_and_backtick_pipe(self):
        self.assertEqual(build.split_cells('| a \\| b | `c | d` | e |'), ['a \\| b', '`c | d`', 'e'])
        self.assertEqual(build.split_cells('| a | | c |'), ['a', '', 'c'])

    def test_cell_count_mismatch(self):
        t = '## 1. 개요\n\n| 가 | 나 | 가 |\n|---|---|---|\n| 1 | 2 |\n| 1 | 2 | 3 | 4 |\n'
        r = guide(t)
        rows = r['trows']
        self.assertEqual([x['cell_count_mismatch'] for x in rows], [True, True])
        self.assertEqual(rows[0]['cells'], {'가': '1', '나': '2'})
        self.assertEqual(rows[1]['cells'], {'가': '1', '나': '2', '가#2': '3', '_extra_1': '4'})
        self.assertEqual(len([w for w in r['warnings'] if '표 셀 수' in w]), 2)

    def test_section_kinds(self):
        self.assertEqual(build.core_kind('2. 확정 값'), 'fixed')
        self.assertEqual(build.core_kind('미확정 · 회의 필요'), 'undecided')
        self.assertEqual(build.core_kind('3.1 매년 받을 입력'), 'yearly_input')
        self.assertEqual(build.core_kind('에이전트 행동 규칙'), 'agent_rule')
        self.assertIsNone(build.core_kind('1. 개요'))

    def test_section_range_and_kind(self):
        t = '## 2. 확정 값\n\n- a\n\n## 미확정 · 회의 필요\n\n- b\n\n## 개요\n\n- c\n'
        r = guide(t)
        self.assertEqual([(i['section_kind'], i['text'], i['seq']) for i in r['items']],
                         [('fixed', '- a', 0), ('undecided', '- b', 1)])

    def test_continuation_lines(self):
        t = '## 2. 확정 값\n\n- 첫째\n  이어짐\n  - 아래\n둘째 줄 글\n\n새 글 줄\n'
        items = guide(t)['items']
        self.assertEqual([(i['depth'], i['text']) for i in items],
                         [(0, '- 첫째\n이어짐'), (1, '- 아래\n둘째 줄 글'), (0, '새 글 줄')])
        self.assertEqual(build.extract_items(['- x', '\t- y'], [False, False], 1, 3)[1]['depth'], 1)

    def test_struck_through(self):
        self.assertTrue(build.is_struck('- ~~취소된 항목~~'))
        self.assertFalse(build.is_struck('- ~~a~~ 그리고 ~~b~~'))
        self.assertFalse(build.is_struck('- 일반 항목'))

    def test_link_and_label_same_line(self):
        t = '## 2. 확정 값\n\n- [확인·공식] 설명 [링크](https://a.b/c) [해석] 끝 [확인](https://x.y)\n'
        it = guide(t)['items'][0]
        self.assertEqual(it['labels'], ['확인', '해석'])

    def test_meta_line(self):
        t = '# 제목\n\n> 구분: 고정 · 최종 수정: 2026-11-19 · 메모\n\n## 1. 개요\n> 무시: 값\n'
        r = guide(t)
        self.assertEqual(r['doc']['meta'], {'구분': '고정', '최종 수정': '2026-11-19', '_raw': ['메모']})
        self.assertEqual(r['doc']['title'], '제목')
        self.assertEqual(r['doc']['part'], 'A파트v6')
        self.assertEqual((r['doc']['part_letter'], r['doc']['part_version']), ('A', 'v6'))

    def test_setext_suspect(self):
        t = '# 제목\n\n일반 글\n---\n\n- 목록\n---\n\n| a |\n|---|\n'
        r = guide(t)
        self.assertEqual(build.setext_suspects(build.split_lines(t), build.fence_mask(build.split_lines(t))), [4])
        self.assertEqual(len([w for w in r['warnings'] if 'setext' in w]), 1)

    def test_same_input_same_id(self):
        t = '## 2. 확정 값\n\n- a\n\n| x |\n|---|\n| 1 |\n'
        a, b = guide(t), guide(t)
        self.assertEqual(a, b)
        self.assertEqual(a['doc']['id'], spec.make_id('doc', GP))
        self.assertEqual(a['items'][0]['id'], spec.make_id('item', a['doc']['id'], 0))
        self.assertEqual(spec.chunk_id('s', 'f.md', 0, '본문'), spec.chunk_id('s', 'f.md', 0, '본문'))

    def test_research_facts(self):
        t = ('# 03. 예시\n\n## 1. 전국\n\n### ① 공식\n\n| ID | 자료 | 내용 | 수치 | 라벨 | 출처 |\n|---|---|---|---|---|---|\n'
             '| 03-01 | 조사 | 내용 | 59.2% | [확인] | [기사](https://a.b/c) · [원문](https://d.e/f) |\n\n'
             '## 2. 사례\n\n| 사례 | 내용 | 라벨 | 출처 |\n|---|---|---|---|\n| 용인 | 설명 | [확인] | 없음 |\n\n'
             '| 항목 | 내용 | 상태 |\n|---|---|---|\n| x | y | z |\n')
        r = build.parse_doc(RP, t, 'research', frozenset({'03-01'}))
        f1, f2 = r['facts']
        self.assertEqual((f1['source_id'], f1['fact_key'], f1['title'], f1['value']), ('03-01', '03-01', '조사', '59.2%'))
        self.assertEqual((f1['section_heading'], f1['urls']), ('① 공식', ['https://a.b/c', 'https://d.e/f']))
        self.assertEqual((f2['fact_key'], f2['title'], f2['value'], f2['source_id']), ('용인', '용인', None, None))
        self.assertEqual((f2['table_seq'], f2['row_no']), (1, 0))
        self.assertEqual(r['info'], {'tables': 3, 'empty_tables': [], 'fact_tables': [0, 1]})
        self.assertEqual(r['doc']['author'], 'kimseunghee')
        self.assertEqual(r['items'] + r['trows'], [])


if __name__ == '__main__':
    unittest.main()
