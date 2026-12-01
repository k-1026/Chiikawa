"""요청 하나에서 쓰는 모델 선택과 '작성 → 검토 → 한 번 고치기'.
검토는 결과물(기획안 초안, 장별 설명 글, 캐러셀 문구)에만 쓴다."""
import sys
from pathlib import Path

AI_DIR = Path(__file__).resolve().parent.parent / 'ai_v06'
MATERIAL_MAX = 60000
NOTHING = '수정 없음'


def _guide(*parts):
    return AI_DIR.joinpath(*parts).read_text(encoding='utf-8').strip()


def _reviewer_prompt():
    if str(AI_DIR) not in sys.path:
        sys.path.append(str(AI_DIR))
    from agent_core import agents
    return agents.prompt(AI_DIR / '정의', 'reviewer')


class Choice:
    """writer 가 쓰고, reviewer 가 있으면 결과물을 한 번 검토받아 고친다. notes 는 화면에 알릴 말."""

    def __init__(self, writer, writer_label, reviewer=None, reviewer_label=''):
        self.writer, self.writer_label = writer, writer_label
        self.reviewer, self.reviewer_label = reviewer, reviewer_label
        self.notes = []

    def _note(self, text):
        if text not in self.notes:
            self.notes.append(text)

    def polish(self, draft, value, material, system, parse, **options):
        """draft 는 처음 쓴 글, value 는 그것을 읽은 값. parse(고친 글) 이 실패하면 처음 값을 돌려준다.
        options 는 고칠 때 작성 모델에 그대로 넘긴다."""
        if self.reviewer is None:
            return value
        material = material[:MATERIAL_MAX]
        try:
            feedback = self.reviewer.ask('## 자료\n%s\n\n## 초안\n%s' % (material, draft), system=_reviewer_prompt()).strip()
            if not feedback:
                raise ValueError('빈 검토')
            if feedback.startswith(NOTHING):
                self._note('%s 작성 → %s 검토: 고칠 점이 없었어요.' % (self.writer_label, self.reviewer_label))
                return value
            revised = self.writer.ask('## 자료\n%s\n\n## 처음 쓴 글\n%s\n\n## 검토 의견\n%s' % (material, draft, feedback),
                                      system=system + '\n\n' + _guide('지침', 'revise.md'), **options)
            out = parse(revised)
        except Exception as e:   # 검토가 실패해도 처음 결과는 보여 준다
            print('review failed:', type(e).__name__, file=sys.stderr)
            self._note('%s 검토를 마치지 못했어요. 아래는 %s가 처음 쓴 결과예요.' % (self.reviewer_label, self.writer_label))
            return value
        self._note('%s 작성 → %s 검토를 반영했어요.' % (self.writer_label, self.reviewer_label))
        return out
