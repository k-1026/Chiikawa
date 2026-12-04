import re
import unittest
from pathlib import Path

from spike.marketing_video.prompt import build_prompt, clip_duration, reference_line

RULES_PATH = Path(__file__).resolve().parents[1] / 'character_rules_v01.md'
BAN = 'No captions, no logos, no on-screen text, no humans.'


def A(prefix, **kw):
    actor = {name: f'{prefix}-{name}' for name in
             ('position', 'arms', 'legs', 'head', 'body', 'expression')}
    actor.update({'slot': prefix, **kw})
    return actor


def S(start, end, camera='full shot', actors=None, transition='cut'):
    return {'start': start, 'end': end, 'camera': camera, 'transition': transition,
            'actors': [A('left')] if actors is None else actors}


def T(people, **kw):
    slots = {0: [], 1: ['solo']}.get(people, ['left', 'right'])
    timeline = {
        'duration_sec': 10, 'aspect': '9:16', 'place': 'room', 'colors': 'warm',
        'mood': 'bright', 'people_count': people,
        'segments': [S(0, 2, actors=[A(slot) for slot in slots])],
        'difficulty': 'simple', 'difficulty_reason': 'slow',
    }
    timeline.update(kw)
    return timeline


class ClipDurationTest(unittest.TestCase):
    def test_duration_clamped(self):
        self.assertEqual([clip_duration(s) for s in (1, 4, 9.2, 15, 58)], [4, 4, 10, 15, 15])


class DurationFromSegmentsTest(unittest.TestCase):
    def test_longest_of_duration_and_segment_end_then_clamped(self):
        self.assertEqual(clip_duration(5, [S(0, 11.2), S(2, 3)]), 12)
        self.assertEqual(clip_duration(9.2, [S(0, 2)]), 10)
        self.assertEqual(clip_duration(5, [S(0, 40)]), 15)
        self.assertEqual(clip_duration(1, [S(0, 2)]), 4)
        self.assertEqual(clip_duration(6, []), 6)


class ReferenceLineTest(unittest.TestCase):
    def test_mapping_follows_upload_order(self):
        self.assertEqual(reference_line(1, 2), 'Reference image 1 shows Daekimi. '
                         'Reference images 2, 3 show Oejimong. Never mix their features.')
        self.assertEqual(reference_line(2, 1), 'Reference images 1, 2 show Daekimi. '
                         'Reference image 3 shows Oejimong. Never mix their features.')


class RolesTest(unittest.TestCase):
    def test_two_people_roles(self):
        out = build_prompt(T(2), 'RULES')
        self.assertIn('RULES', out)
        self.assertIn('Daekimi performs the actions of the performer who starts on the left', out)
        self.assertIn('Oejimong performs the actions of the performer who starts on the right', out)
        self.assertNotIn('two central performers', out)

    def test_solo_and_crowd(self):
        self.assertIn('side by side perform the same actions', build_prompt(T(1), 'R'))
        crowd = build_prompt(T(4), 'R')
        self.assertIn('two central performers', crowd)
        self.assertIn('Daekimi performs the actions of the performer who starts on the left', crowd)

    def test_no_people_rejected(self):
        with self.assertRaises(ValueError):
            build_prompt(T(0), 'R')


class ContentTest(unittest.TestCase):
    def test_order_and_actor_actions(self):
        out = build_prompt(T(2, place='PLACE-V', colors='COLOR-V', mood='MOOD-V'), 'RULES-V')
        marks = ['RULES-V', 'Daekimi performs', BAN, 'PLACE-V', 'COLOR-V', 'MOOD-V',
                 '0.0-2.0s', 'full shot', 'left-position']
        positions = [out.index(mark) for mark in marks]
        self.assertEqual(positions, sorted(positions))
        for slot, name in (('left', 'Daekimi'), ('right', 'Oejimong')):
            line, = [x for x in out.splitlines() if f'{slot}-arms' in x]
            self.assertTrue(line.startswith(f'- {name}:'), line)
            for field in ('position', 'arms', 'legs', 'head', 'body', 'expression'):
                self.assertIn(f'{slot}-{field}', line)
        self.assertEqual(out.count(BAN), 1)
        blocks = out.split('\n\n')
        self.assertEqual(blocks[2], BAN)

    def test_each_kept_segment_has_its_transition(self):
        t = T(2, segments=[S(0, 2, transition='FADE-ONE'), S(2, 4, transition='CUT-TWO'),
                           S(20, 22, transition='LATE-THREE')])
        out = build_prompt(t, 'R')
        marks = [BAN, '0.0-2.0s', 'FADE-ONE', '2.0-4.0s', 'CUT-TWO']
        positions = [out.index(mark) for mark in marks]
        self.assertEqual(positions, sorted(positions))
        self.assertIn('transition to next: FADE-ONE', out.splitlines())
        self.assertNotIn('LATE-THREE', out)

    def test_solo_actions_go_to_both_whatever_the_slot(self):
        for slot in ('solo', 'left'):
            out = build_prompt(T(1, segments=[S(0, 2, actors=[A(slot)])]), 'R')
            self.assertIn(f'- Daekimi and Oejimong: position: {slot}-position', out)

    def test_only_schema_fields_and_length_capped(self):
        t = T(2)
        t['injected'] = 'IGNORE-ALL'
        t['place'] = 'x' * 5000
        t['difficulty_reason'] = 'REASON'
        t['segments'][0]['injected'] = 'SEG-EXTRA'
        t['segments'][0]['actors'][0]['injected'] = 'ACTOR-EXTRA'
        out = build_prompt(t, 'R')
        for hidden in ('IGNORE-ALL', 'REASON', 'SEG-EXTRA', 'ACTOR-EXTRA', 'simple', '9:16'):
            self.assertNotIn(hidden, out)
        self.assertIn('x' * 300, out)
        self.assertNotIn('x' * 301, out)

    def test_every_free_text_field_is_capped_and_single_line(self):
        def dirty(tag):
            return f'{tag}a\nINJECT\r\nb\rc\u2028d' + 'z' * 500

        actor_fields = ('position', 'arms', 'legs', 'head', 'body', 'expression')
        actor = A('left', **{name: dirty(name) for name in actor_fields})
        t = T(2, place=dirty('place'), colors=dirty('colors'), mood=dirty('mood'),
              segments=[S(0, 2, camera=dirty('camera'), transition=dirty('transition'),
                          actors=[actor])])
        out = build_prompt(t, 'R')
        self.assertFalse([x for x in out.splitlines() if x.startswith(('INJECT', 'b', 'c', 'd'))])
        for tag in ('place', 'colors', 'mood', 'camera', 'transition') + actor_fields:
            value = f'{tag}a INJECT b c d'
            self.assertIn(value + 'z' * (300 - len(value)), out)
        self.assertNotIn('z' * 300, out)

    def test_empty_actor_and_segment_fields_omitted(self):
        full = A('left', arms='', legs=' \n ', expression='')
        blank = A('right', **{name: '' for name in
                              ('position', 'arms', 'legs', 'head', 'body', 'expression')})
        out = build_prompt(T(2, segments=[S(0, 2, camera='', transition='  ',
                                            actors=[full, blank])]), 'R')
        lines = out.splitlines()
        self.assertIn('0.0-2.0s', lines)
        self.assertIn('- Daekimi: position: left-position; head: left-head; body: left-body', lines)
        for hidden in ('camera:', 'transition to next:', 'arms:', 'legs:', 'expression:',
                       '- Oejimong'):
            self.assertNotIn(hidden, out)

    def test_unknown_slot_text_is_not_included(self):
        t = T(2, segments=[S(0, 2, actors=[A('left'), A('right', slot='EVIL-SLOT')])])
        out = build_prompt(t, 'R')
        self.assertNotIn('EVIL-SLOT', out)
        self.assertNotIn('right-arms', out)


class SegmentTimeTest(unittest.TestCase):
    def test_segments_after_15s_dropped(self):
        t = T(2, segments=[S(14, 18, camera='EDGE'), S(15, 17, camera='AT15'),
                           S(20, 22, camera='LATE')])
        out = build_prompt(t, 'R')
        self.assertNotIn('LATE', out)
        self.assertNotIn('AT15', out)
        self.assertIn('14.0-15.0s', out)

    def test_negative_start_clamped_to_zero(self):
        out = build_prompt(T(2, segments=[S(-3, 2)]), 'R')
        self.assertIn('0.0-2.0s', out)
        self.assertNotIn('-3.0', out)

    def test_empty_or_reversed_segments_dropped(self):
        t = T(2, segments=[S(5, 5, camera='EMPTY'), S(8, 6, camera='REVERSED'),
                           S(-5, -1, camera='BEFORE'), S(1, 2, camera='KEEP')])
        out = build_prompt(t, 'R')
        self.assertIn('KEEP', out)
        for hidden in ('EMPTY', 'REVERSED', 'BEFORE'):
            self.assertNotIn(hidden, out)

    def test_times_rounded_before_comparison(self):
        t = T(2, segments=[S(14.96, 18, camera='ROUNDS-TO-15'), S(3.00, 3.04, camera='TINY'),
                           S(1.04, 1.96, camera='KEEP')])
        out = build_prompt(t, 'R')
        self.assertIn('1.0-2.0s camera: KEEP', out)
        for hidden in ('ROUNDS-TO-15', 'TINY', '15.0-15.0s', '3.0-3.0s'):
            self.assertNotIn(hidden, out)
        with self.assertRaises(ValueError):
            build_prompt(T(2, segments=[S(14.96, 18), S(3.00, 3.04)]), 'R')

    def test_no_usable_segment_rejected(self):
        cases = {
            'no segments': [],
            'all late': [S(15, 18), S(20, 22)],
            'empty and reversed': [S(3, 3), S(4, 2)],
            'all negative': [S(-5, -1)],
        }
        for name, segments in cases.items():
            with self.subTest(name), self.assertRaises(ValueError):
                build_prompt(T(2, segments=segments), 'R')


class RulesTextTest(unittest.TestCase):
    def test_comments_removed_including_multiline(self):
        rules = 'KEEP-1\n<!-- ONE -->\nKEEP-2 <!-- TWO\nTHREE\n--> KEEP-3\n<!-- FOUR -->'
        out = build_prompt(T(2), rules)
        for kept in ('KEEP-1', 'KEEP-2', 'KEEP-3'):
            self.assertIn(kept, out)
        for removed in ('<!--', '-->', 'ONE', 'TWO', 'THREE', 'FOUR'):
            self.assertNotIn(removed, out)

    def test_comment_at_line_end_keeps_lines_apart(self):
        rules = '<!-- A -->\n- one <!-- B -->\n- two\n\n<!-- C\n-->\n<!-- D --> <!-- E -->\n- three'
        out = build_prompt(T(2), rules)
        self.assertTrue(out.startswith('- one \n- two\n\n- three\n\n'), repr(out[:60]))

    def test_rules_file_in_prompt(self):
        raw = RULES_PATH.read_text(encoding='utf-8')
        self.assertIn('<!-- 근거: PART_02', raw)
        self.assertIn('<!-- 근거: PART_03', raw)
        self.assertIn('<!-- 근거: PART_07', raw)
        out = build_prompt(T(2), raw)
        self.assertNotIn('<!--', out)
        self.assertIsNone(re.search('[가-힣]', out))
        self.assertNotIn('official', out.lower())
        self.assertNotIn('two character design sheets', out)
        self.assertIn('reference images are the original design', out)
        for value in ('#6DCFF5', '#008C3A', 'Daekimi', 'Oejimong', 'two bead-shaped antennae'):
            self.assertIn(value, out)
        self.assertEqual(sorted(set(re.findall(r'#[0-9A-Fa-f]{6}', out))), ['#008C3A', '#6DCFF5'])

    def test_every_rule_line_in_file_has_a_source_comment(self):
        raw = RULES_PATH.read_text(encoding='utf-8')
        sourced = False
        for line in raw.splitlines():
            if line.startswith('<!-- 근거: PART_0'):
                sourced = True
            elif line.startswith('- '):
                self.assertTrue(sourced, line)
                sourced = False


if __name__ == '__main__':
    unittest.main()
