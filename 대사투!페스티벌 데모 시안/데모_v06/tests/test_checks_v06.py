"""기획안 자동 검사 시험 (AI 없이). 맞는 값은 잡지 않고, 틀린 값은 잡고, 못 읽는 값은 추측하지 않는다."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
import checks_v06 as C
from plan_schema_v06 import apply_fixed, apply_conditions, normalize_plan
from workflow_v06 import review_report

COND = {'year': '2027', 'period': '8월 20일(금)~22일(일)', 'place': '두류공원', 'host': '대구광역시', 'concept': '지역 상권 연계',
        'goal': '체류 확대', 'scale': '하루 1,000명 내외', 'budget_total': '3억 ~ 5억 원'}


def plan(**over):
    base = apply_conditions({}, COND)
    base.update(period='2027-08-20 ~ 2027-08-22', budget_total='3억~5억 원',
                budget_items=[{'item': '무대', 'basis': '1억 원 × 2식', 'amount': '200,000,000'},
                              {'item': '홍보', 'basis': '견적 예정', 'amount': '1억 5천만 원'},
                              {'item': '합계', 'basis': '', 'amount': '3억 5천만 원'}],
                schedule=[['낮', '개장', '골든벨', '결승']],
                narr={'outline': '□ 개최 기간: 2027년 8월 20일(금)~8월 22일(일)\n○ 예상 관람객: 하루 1,000명 내외\n- 2025년 8월 1일(금) 관측값을 참고한다.\n- 홍보 시작: 2027년 6월 21일(월)'})
    base.update(over)
    return apply_fixed(normalize_plan(base))


def kinds(p, cond=COND):
    return sorted(f['kind'] for f in C.run(p, cond)['findings'])


class Money(unittest.TestCase):
    def test_amounts(self):
        for text, value in [('3억 5천만 원', 350_000_000), ('1,500만원', 15_000_000), ('200,000', 200_000), ('약 2억 원 [추정]', 200_000_000),
                            ('1.5억', 150_000_000), ('50만 원 (부가세 포함)', 500_000)]:
            self.assertEqual(C.parse_won(text), value, text)
        for text in ['산정 요청', '미입력', '', '무대 1식', '1억 원 내외로 협의', '3 5억', '10% 이내']:
            self.assertIsNone(C.parse_won(text), text)

    def test_ranges(self):
        self.assertEqual(C.parse_budget_range('3억 ~ 5억 원'), (300_000_000, 500_000_000))
        self.assertEqual(C.parse_budget_range('3 ~ 5 억 원'), (300_000_000, 500_000_000))
        self.assertEqual(C.parse_budget_range('5억 원 이내'), (0, 500_000_000))
        self.assertEqual(C.parse_budget_range('4억 원'), (400_000_000, 400_000_000))
        for text in ['산정 요청', '5 ~ 3억', '100', '']:
            self.assertIsNone(C.parse_budget_range(text), text)

    def test_products(self):
        self.assertEqual(C.parse_product('50,000원 × 20개 × 3회'), 3_000_000)
        self.assertEqual(C.parse_product('2만 원/명 x 100명'), 2_000_000)
        for text in ['무대 임차 × 2', '3 × 4', '50,000원 × 20개 + 부가세', '견적 후 확정']:
            self.assertIsNone(C.parse_product(text), text)


class Findings(unittest.TestCase):
    def test_correct_plan_has_no_findings(self):
        self.assertEqual(C.run(plan(), COND), {'findings': [], 'skipped': []})

    def test_wrong_total_and_calculation(self):
        rows = plan()['budget_items']
        rows[2]['amount'] = '4억 원'
        rows[0]['basis'] = '1억 원 × 3식'
        self.assertEqual(kinds(plan(budget_items=rows)), ['calc', 'sum'])

    def test_over_and_under_budget_range(self):
        over = [{'item': '무대', 'basis': '', 'amount': '6억 원'}]
        under = [{'item': '무대', 'basis': '', 'amount': '1억 원'}]
        self.assertEqual(kinds(plan(budget_items=over)), ['range'])
        self.assertEqual(kinds(plan(budget_items=under)), ['range'])

    def test_unreadable_amount_is_reported_as_skipped_not_guessed(self):
        out = C.run(plan(budget_items=[{'item': '무대', 'basis': '', 'amount': '견적 필요'}, {'item': '합계', 'basis': '', 'amount': '4억 원'}]), COND)
        self.assertEqual(out['findings'], [])
        self.assertIn('무대', out['skipped'][0])

    def test_open_budget_condition_is_not_compared(self):
        cond = dict(COND, budget_total='산정 요청')
        out = C.run(plan(budget_total='산정 요청'), cond)
        self.assertEqual(out['findings'], [])
        self.assertTrue(any('예산 범위' in s for s in out['skipped']))

    def test_edited_values_that_differ_from_conditions(self):
        self.assertEqual(kinds(plan(place='수성못')), ['condition'])
        self.assertEqual(kinds(plan(place='대구 두류공원 일원')), [])
        self.assertEqual(kinds(plan(budget_total='9억 원', budget_items=[])), ['budget'])
        self.assertIn('condition', kinds(plan(period='2027-08-27 ~ 2027-08-29', narr={})))

    def test_text_date_weekday_and_people(self):
        wrong = {'outline': '□ 개최 기간: 2027년 8월 27일(금)\n○ 예상 관람객: 하루 5,000명\n- 8/20(토) 개막'}
        self.assertEqual(kinds(plan(narr=wrong)), ['people', 'period', 'weekday'])
        fine = {'safety': '- 순간 최대 예상 관람객 5,000명은 협의 예정\n- 2024년 8월 3일(토) 폭염 관측'}
        self.assertEqual(kinds(plan(narr=fine)), [])

    def test_empty_schedule_day(self):
        self.assertEqual(kinds(plan(schedule=[['낮', '개장', '', '결승']])), ['schedule'])

    def test_a_year_followed_by_a_temperature_is_not_a_date(self):
        text = '폭염 기록: 2024년 32.8℃, 2025년 36.3℃, 2026년 34.1℃'
        self.assertEqual([k for k in kinds(plan(narr={'safety': text})) if k == 'date'], [])
        for bad in ['2027년 13월 2일', '2027-02-30', '2027. 4. 31.', '2027년 2/30']:
            self.assertIn('date', kinds(plan(narr={'safety': bad})), bad)


class Review(unittest.TestCase):
    def test_review_shows_findings_without_blocking(self):
        rows = plan()['budget_items']
        rows[2]['amount'] = '4억 원'
        good = review_report({'plan': plan(), 'conditions': COND, 'messages': []})
        bad = review_report({'plan': plan(budget_items=rows), 'conditions': COND, 'messages': []})
        self.assertEqual([f['kind'] for f in bad['auto']['findings']], ['sum'])
        self.assertEqual(good['blockers'], bad['blockers'])  # 검사 결과는 제출을 막지 않는다
        self.assertEqual(review_report({'plan': None, 'conditions': {}, 'messages': []})['auto'], None)


if __name__ == '__main__':
    unittest.main()
