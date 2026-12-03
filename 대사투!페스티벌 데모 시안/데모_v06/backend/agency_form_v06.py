"""우리 기관 양식: 담당자가 올린 기관 양식(DOCX·HWPX·PDF·TXT)에서 목차를 읽고, 기획안을 그 목차 순서·제목으로 만든다.
- 목차 읽기는 AI 를 쓰지 않는다(같은 파일이면 늘 같은 결과).
- 목차마다 우리 기획안의 장(narrative 키)을 짝짓는다. 짝이 없는 목차는 'x1'.. 키로 AI 가 그 목차의 작성 요령에 맞춰 새로 쓴다.
- 어느 목차에도 들어가지 않은 우리 장은 맨 뒤 '붙임'에 모아 내용이 사라지지 않게 한다."""
import base64
import binascii
import io
import re
from pathlib import PurePosixPath

from plan_schema_v06 import NARRATIVE_CHAPTERS

MAX_FILE = 8 * 1024 * 1024
MAX_SECTIONS = 12
MAX_TITLE = 60
MAX_HINT = 400
MAX_ITEMS = 10
EXTENSIONS = ('.docx', '.hwpx', '.pdf', '.txt', '.md')
CUSTOM = tuple('x%d' % i for i in range(1, MAX_SECTIONS + 1))   # 짝이 없는 목차의 설명 글 키
KEYS = tuple(k for k, _ in NARRATIVE_CHAPTERS)


class FormError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


# 우리 장을 찾는 낱말. 제목에서 먼저 찾고, 없으면 세부 항목·작성 요령에서 찾는다.
WORDS = {
    'overview': ('요약', '사업 개요', '사업개요'),
    'outline': ('행사 개요', '축제 개요', '개요', '기간', '장소', '일시'),
    'background': ('배경', '필요성', '현황', '추진 근거'),
    'purpose': ('목적', '목표', '컨셉', '콘셉트', '방향', '차별'),
    'programs': ('프로그램', '콘텐츠', '세부 추진', '세부 계획', '행사 내용', '주요 내용', '운영 내용'),
    'space': ('공간', '동선', '배치', '부스'),
    'organization': ('추진 체계', '추진체계', '조직', '일정', '일자별', '인력', '운영 체계', '협력'),
    'promotion': ('홍보', '마케팅', '광고'),
    'safety': ('안전', '위기', '재난', '응급'),
    'budget': ('예산', '사업비', '소요', '재원', '비용'),
    'effects': ('기대 효과', '기대효과', '효과', '성과', '평가'),
    'goods': ('굿즈', '기념품', '캐릭터 상품'),
}

ROMAN = 'ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩⅪⅫ'
TOP_ROMAN = re.compile(r'^\s*([%s]|(?:XI{0,2}|I[XV]|V?I{0,3}))\s*[.)．]\s*(\S.*)$' % ROMAN)
TOP_NUMBER = re.compile(r'^\s*(\d{1,2})\s*[.)．]\s*(\S.*)$')
ITEM = re.compile(r'^\s*(?:\d{1,2}\s*[.)．]|[가-하]\s*[.)．]|\(\d{1,2}\)|[□○◦▪■●-])\s*(\S.*)$')


def _plain(value, n):
    return ' '.join(str(value or '').split())[:n]


def read_text(name, raw):
    """올린 파일에서 글을 읽는다. PDF 는 글자가 든 PDF 만 읽는다(스캔본은 안 됨)."""
    ext = PurePosixPath(name).suffix.lower()
    if ext not in EXTENSIONS:
        raise FormError('기관 양식은 DOCX·HWPX·PDF·TXT 파일로 올려 주세요. HWP 는 한글에서 HWPX 나 PDF 로 저장한 뒤 올려 주세요.')
    import attachments_v06 as A
    try:
        if ext in ('.docx', '.hwpx'):
            return A.office_text(raw, ext)
        if ext == '.pdf':
            if not raw.startswith(b'%PDF-'):
                raise FormError('올바른 PDF 파일이 아니에요.')
            from pypdf import PdfReader
            return '\n'.join(page.extract_text() or '' for page in PdfReader(io.BytesIO(raw)).pages[:30])
        return A.decode_text(raw)
    except FormError:
        raise
    except A.AttachmentError as e:
        raise FormError(str(e)) from None
    except Exception:
        raise FormError('양식 파일을 읽지 못했어요. 암호가 걸렸거나 손상된 파일인지 확인해 주세요.') from None


def _title_like(text):
    """목차 제목처럼 짧고 문장으로 끝나지 않는 줄."""
    return 1 < len(text) <= MAX_TITLE and not text.startswith('※') and not re.search(r'[.。]$|(니다|한다|할 것|하시오)$', text)


def parse(text):
    """글에서 양식 이름과 목차(큰 제목·세부 항목·작성 요령)를 뽑는다."""
    lines = [' '.join(l.split()) for l in str(text or '').replace('\r', '').split('\n')]
    lines = [l for l in lines if l and not re.fullmatch(r'\[본문 \d+\]', l)]
    roman = any(TOP_ROMAN.match(l) and _title_like(TOP_ROMAN.match(l)[2]) and TOP_ROMAN.match(l)[1] for l in lines)
    top = TOP_ROMAN if roman else TOP_NUMBER
    name, sections = '', []
    for line in lines:
        m = top.match(line)
        if m and m[1] and _title_like(m[2]):
            sections.append({'title': _plain(line, MAX_TITLE), 'items': [], 'hint': ''})
            continue
        if not sections:
            if not name and len(line) <= 80:
                name = line
            continue
        cur = sections[-1]
        item = ITEM.match(line)
        if item and _title_like(item[1]) and len(cur['items']) < MAX_ITEMS:
            cur['items'].append(_plain(item[1], MAX_TITLE))
        elif len(cur['hint']) < MAX_HINT:
            cur['hint'] = _plain((cur['hint'] + ' ' + line).strip(), MAX_HINT)
    if len(sections) < 2:
        raise FormError('양식에서 목차(Ⅰ. Ⅱ. 또는 1. 2. 로 시작하는 큰 제목)를 2개 이상 찾지 못했어요. 목차가 글자로 들어 있는 파일인지 확인해 주세요.')
    return {'name': _plain(name, 80), 'sections': sections[:MAX_SECTIONS]}


def _score(key, section):
    title = section['title']
    rest = ' '.join(section['items']) + ' ' + section['hint']
    return 2 if any(w in title for w in WORDS[key]) else 1 if any(w in rest for w in WORDS[key]) else 0


def match(form):
    """목차마다 우리 장을 짝짓는다. 한 장은 가장 잘 맞는(같으면 앞) 목차 하나에만 들어간다."""
    sections = [dict(s, keys=[]) for s in form['sections']]
    for key in KEYS:
        scores = [_score(key, s) for s in sections]
        best = max(scores)
        if best:
            sections[scores.index(best)]['keys'].append(key)
    n = 0
    for s in sections:
        if s['keys']:
            s['custom'] = None
        else:
            n += 1
            s['custom'] = CUSTOM[n - 1]
    used = {k for s in sections for k in s['keys']}
    return {'name': form['name'], 'sections': sections, 'left': [k for k in KEYS if k not in used]}


def from_upload(body):
    name = PurePosixPath(str(body.get('name', '')).replace('\\', '/')).name[:180]
    encoded = body.get('data')
    if not isinstance(encoded, str) or len(encoded) > ((MAX_FILE + 2) // 3) * 4:
        raise FormError('양식 파일은 8MB 까지 올릴 수 있어요.')
    try:
        raw = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error):
        raise FormError('파일을 받지 못했어요. 다시 올려 주세요.') from None
    if not raw:
        raise FormError('비어 있는 파일이에요.')
    out = match(parse(read_text(name, raw)))
    out['file'] = name
    return out


def clean(value):
    """저장할 때 모양을 다시 확인한다. 화면에서 고친 짝짓기(keys)도 여기서 걸러진다."""
    if not isinstance(value, dict) or not isinstance(value.get('sections'), list):
        return None
    sections, used, n = [], set(), 0
    for s in value['sections'][:MAX_SECTIONS]:
        if not isinstance(s, dict) or not _plain(s.get('title'), MAX_TITLE):
            continue
        keys = [k for k in (s.get('keys') or []) if k in KEYS and k not in used]
        used.update(keys)
        custom = None
        if not keys:
            n += 1
            custom = CUSTOM[n - 1]
        sections.append({'title': _plain(s.get('title'), MAX_TITLE), 'items': [_plain(i, MAX_TITLE) for i in (s.get('items') or [])[:MAX_ITEMS] if _plain(i, MAX_TITLE)],
                         'hint': _plain(s.get('hint'), MAX_HINT), 'keys': keys, 'custom': custom})
    if len(sections) < 2:
        return None
    return {'name': _plain(value.get('name'), 80), 'file': _plain(value.get('file'), 180), 'sections': sections,
            'left': [k for k in KEYS if k not in used]}


def custom_guides(form):
    """짝이 없는 목차: {키: (제목, 써야 할 내용)}. AI 가 이 목차에 맞춰 새로 쓴다."""
    out = {}
    for s in (form or {}).get('sections', []):
        if s.get('custom'):
            want = '기관 양식의 이 목차에 맞춰 쓴다.'
            if s['items']:
                want += ' 세부 항목마다 □ 제목을 두고 쓴다: ' + ' / '.join(s['items']) + '.'
            if s['hint']:
                want += ' 양식의 작성 요령: ' + s['hint']
            out[s['custom']] = (s['title'], want)
    return out


def brief(workspace):
    """기획봇 대화에 넣을 기관 양식 목차 안내. 우리 기관 양식을 쓰지 않으면 빈 글."""
    w = workspace or {}
    form = w.get('agency_form') if (w.get('flow') or {}).get('template') == 'agency' else None
    form = clean(form) if form else None
    if not form:
        return ''
    lines = ['우리 기관 양식「%s」을 쓴다. 답변과 기획안은 이 목차 순서·제목에 맞춘다:' % (form['name'] or form['file'] or '기관 양식')]
    for s in form['sections']:
        line = '- ' + s['title']
        if s['items']:
            line += ' (세부: ' + ' / '.join(s['items']) + ')'
        if s['hint']:
            line += ' — 작성 요령: ' + s['hint'][:200]
        lines.append(line)
    return '\n'.join(lines)
