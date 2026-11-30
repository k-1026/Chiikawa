# -*- coding: utf-8 -*-
"""보관 원문 파일에서 글자를 뽑아 청크 본문과 대조하는 공통 함수.

허용하는 정규화: (1) 모든 공백 제거 (2) HTML 태그·주석·script·style 제거와 문자 참조 해제 (3) 유니코드 NFC.
그 밖의 글자는 바꾸지 않는다.
"""
import html
import os
import re
import sys
import unicodedata
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def squash(s):
    return re.sub(r"\s+", "", unicodedata.normalize("NFC", s))


def html_to_text(raw):
    t = re.sub(r"(?s)<script.*?</script>|<style.*?</style>|<!--.*?-->", "", raw)
    return html.unescape(re.sub(r"<[^>]+>", "\n", t))


CACHE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".cache", "original_text")


def original_text(path):
    """원문 파일의 글자(공백 제거·NFC). 큰 PDF 는 뽑는 데 몇 분 걸리므로 파일 SHA-256 별로 결과를 저장해 둔다."""
    import hashlib
    key = hashlib.sha256(open(path, "rb").read()).hexdigest()
    cached = os.path.join(CACHE_DIR, key + ".txt")
    if os.path.exists(cached):
        return open(cached, encoding="utf-8").read()
    text = _extract(path)
    os.makedirs(CACHE_DIR, exist_ok=True)
    with open(cached, "w", encoding="utf-8") as f:
        f.write(text)
    return text


def _extract(path):
    """형식: html, md/txt, pdf, hwp, hwpx."""
    low = path.lower()
    if low.endswith(".hwp"):
        from hwp5 import hwp_text
        return squash(hwp_text(path))
    if low.endswith(".hwpx"):
        z = zipfile.ZipFile(path)
        names = sorted(x for x in z.namelist() if x.startswith("Contents/section") and x.endswith(".xml"))
        return squash(html.unescape(re.sub(r"<[^>]+>", "", "".join(z.read(x).decode("utf-8") for x in names))))
    if low.endswith(".pdf"):
        import pypdf
        return squash("".join((pg.extract_text() or "") for pg in pypdf.PdfReader(path).pages).replace("\x00", " "))
    raw = open(path, encoding="utf-8", errors="replace").read()
    return squash(html_to_text(raw) if raw.lstrip().startswith("<") or low.endswith((".html", ".htm")) else raw)


def missing_lines(text, original_squashed):
    """청크 본문의 각 줄 가운데 원문에 글자 그대로 없는 줄."""
    return [ln for ln in text.split("\n") if squash(ln) and squash(ln) not in original_squashed]
