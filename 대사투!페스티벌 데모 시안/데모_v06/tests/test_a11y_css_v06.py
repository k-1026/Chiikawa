"""보기 쉬움 점검: 잠긴 단계 글자 대비와 조건 칸 '?' 도움말 단추 크기 (style_v06.css).

- 잠긴 단계는 단추 전체를 흐리게(opacity) 하지 않고 글자색만 연하게 한다. 글자 대비는 4.5:1 이상.
- '?' 도움말 단추는 누르기 쉽게 가로·세로 28px 이상 (WCAG 2.2 최소 24px).
"""
import re
import unittest
from pathlib import Path

CSS = (Path(__file__).resolve().parents[1] / 'style_v06.css').read_text(encoding='utf-8')
BACKGROUNDS = {'흰 바탕': '#ffffff', '페이지 바탕(--bg)': '#f8f7fb'}


def rules():
    """@media 안쪽까지 모든 '선택자{선언}' 을 순서대로."""
    flat = re.sub(r'@media[^{]*\{', '', re.sub(r'/\*.*?\*/', '', CSS, flags=re.S))
    for sel, body in re.findall(r'([^{}]+)\{([^{}]*)\}', flat):
        yield [s.strip() for s in sel.split(',')], body


def last(selector, prop):
    """그 선택자를 직접 가진 규칙 중 마지막 선언 값 (없으면 None)."""
    value = None
    for sels, body in rules():
        if selector in sels:
            for name, val in re.findall(r'([\w-]+)\s*:\s*([^;]+)', body):
                if name == prop:
                    value = val.replace('!important', '').strip()
    return value


def luminance(hex_color):
    h = hex_color.lstrip('#')
    if len(h) == 3:
        h = ''.join(c * 2 for c in h)
    def channel(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def contrast(a, b):
    la, lb = luminance(a), luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


class LockedStepContrastTests(unittest.TestCase):
    def test_locked_steps_are_not_faded_as_a_whole(self):
        for sels, body in rules():
            if any('is-locked' in s for s in sels):
                m = re.search(r'opacity\s*:\s*([\d.]+)', body)
                self.assertFalse(m and float(m.group(1)) < 1, f'{sels} 에 opacity {m and m.group(1)} — 글자까지 흐려져 읽기 어려워요')

    def test_locked_step_text_is_readable(self):
        for target in ('.nav-step.is-locked small', '.plan-step.is-locked small', '.nav-step.is-locked b', '.plan-step.is-locked b'):
            color = last(target, 'color')
            self.assertIsNotNone(color, f'{target} 글자색을 정해 주세요')
            self.assertRegex(color, r'^#[0-9a-fA-F]{3,6}$', f'{target} 는 대비를 잴 수 있게 #색으로')
            for name, bg in BACKGROUNDS.items():
                self.assertGreaterEqual(contrast(color, bg), 4.5, f'{target} {color} 가 {name}에서 대비 부족')


class HelpButtonSizeTests(unittest.TestCase):
    def test_question_button_is_big_enough_to_tap(self):
        for prop in ('width', 'height'):
            value = last('.cond-q', prop)
            self.assertIsNotNone(value)
            self.assertGreaterEqual(int(re.match(r'(\d+)px', value).group(1)), 28, f".cond-q {prop}={value}")

    def test_question_mark_is_readable(self):
        color = last('.cond-q', 'color')
        color = {'var(--muted)': '#706d80'}.get(color, color)
        self.assertGreaterEqual(contrast(color, '#ffffff'), 4.5)


if __name__ == '__main__':
    unittest.main()
