"""'모르면 미정 가능' 조건 시험: 미정은 통과시키되, AI 가 채우지 못하고 제출본에서는 빈칸으로 남아야 한다."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from conditions_v06 import LABELS, UNDECIDABLE, UNDECIDED, missing_conditions
from plan_schema_v06 import apply_conditions, condition_values, has_gap, is_blank

FULL = {'year': '2027', 'host': '대구시', 'concept': '상권 연계', 'programs': '골든벨', 'scale': '하루 3,000명 내외', 'theme': '사투리',
        'period': '2027-08-20 ~ 2027-08-22', 'place': '두류 야외음악당', 'budget_total': '3억 ~ 5억 원', 'target': '가족', 'goal': '상권'}


class Undecided(unittest.TestCase):
    def test_only_optional_conditions_may_be_undecided(self):
        self.assertEqual(set(LABELS) - set(UNDECIDABLE), {'year', 'period', 'concept', 'programs', 'place'})
        for key in LABELS:
            missing = missing_conditions(dict(FULL, **{key: UNDECIDED}))
            self.assertEqual(missing == [], key in UNDECIDABLE, key)
        for key in UNDECIDABLE:     # 그냥 '미정'이나 빈칸은 여전히 통과하지 않는다
            for value in ['', '미정', '모름']:
                self.assertIn(key, missing_conditions(dict(FULL, **{key: value})), (key, value))

    def test_undecided_stays_blank_in_the_plan(self):
        self.assertTrue(is_blank(UNDECIDED))
        self.assertTrue(has_gap({'host': UNDECIDED}))
        conditions = dict(FULL, host=UNDECIDED, scale=UNDECIDED, budget_total=UNDECIDED, goal=UNDECIDED)
        self.assertEqual(set(condition_values(conditions)), {'place', 'concept', 'period'})

    def test_ai_cannot_invent_a_value_for_an_undecided_condition(self):
        conditions = dict(FULL, host=UNDECIDED, scale=UNDECIDED, budget_total=UNDECIDED, goal=UNDECIDED)
        invented = {'host': 'AI 가 만든 기관', 'visitors': '10만 명', 'budget_total': '9억 원', 'goal': 'AI 목표', 'scope': '그대로'}
        out = apply_conditions(invented, conditions)
        for key in ['host', 'visitors', 'budget_total', 'goal']:
            self.assertEqual(out[key], '', key)
        self.assertEqual(out['scope'], '그대로')


if __name__ == '__main__':
    unittest.main()
