# -*- coding: utf-8 -*-
"""경위만 빼고 원문을 그대로 옮기는 번호 표시 축약본(_tools/src/<ID>.ann.md)을 만든다.

python -X utf8 -I output/지침_축약/_tools/auto_ann.py D0301 D0302 ...   (이미 있는 .ann.md는 덮어쓰지 않음, --force 로 덮어씀)

빼는 것 (사유와 함께 map 블록에 기록)
- "## 0. 이전 버전과 달라진 점" 장 전체        → 변경 경위
- "## 변경 이력" / "## 변경 기록" 장 전체        → 변경 경위
- "> 목차:" 줄                                    → 목차·양식 링크 (manifest가 연결)
- 그림 삽입 줄 "![…](…)"                          → 그림 파일 (텍스트 지침 아님, 자산 위치는 manifest)
나머지 줄은 @@copy 로 글자 그대로 옮긴다. 이 도구로 만든 파일은 사람이 열어 [확인 필요] 줄을 더할 수 있다.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import check_mapping as cm  # noqa: E402

BASE = cm.BASE


def ranges(nums):
    out, start, prev = [], None, None
    for n in nums:
        if start is None:
            start = prev = n
        elif n == prev + 1:
            prev = n
        else:
            out.append((start, prev))
            start = prev = n
    if start is not None:
        out.append((start, prev))
    return ",".join(f"{a}-{b}" if a != b else f"{a}" for a, b in out)


def make(i, force=False):
    manifest = json.loads((BASE / "manifest.json").read_text("utf-8"))
    e = next(g for g in manifest["guidelines"] if g["id"] == i)
    dst = BASE / "_tools" / "src" / f"{i}.ann.md"
    if dst.exists() and not force:
        print(f"[{i}] 이미 있음 — 건너뜀")
        return
    src = subprocess.run(["git", "-C", str(cm.REPO), "show", f"{manifest['meta']['ref']}:{e['source_file']}"],
                         capture_output=True, check=True).stdout.decode("utf-8")
    lines = src.splitlines()
    drop = {}
    sec_start = None
    sec_reason = None

    def close(end):
        if sec_start is not None:
            for k in range(sec_start, end + 1):
                drop[k] = sec_reason

    for n, ln in enumerate(lines, 1):
        if re.match(r"^##\s", ln):
            close(n - 1)
            sec_start = None
            if re.match(r"^##\s*0\.\s*이전 버전", ln):
                sec_start, sec_reason = n, "0장 \"이전 버전과 달라진 점\" — 변경 경위, 원본 파일에 남음"
            elif re.match(r"^##\s*변경\s*(이력|기록)", ln):
                sec_start, sec_reason = n, "변경 경위 — 원본 파일 '변경 이력'에 남음"
        if n not in drop and sec_start is None:
            if re.match(r"^>\s*목차\s*:", ln):
                drop[n] = "목차·양식 링크 — 하네스가 manifest로 찾음"
            elif re.match(r"^\s*!\[", ln):
                drop[n] = "그림 삽입 줄 — 텍스트 지침 아님(그림 파일 위치는 원본·manifest)"
    close(len(lines))

    keep = [n for n in range(1, len(lines) + 1) if n not in drop]
    body = [f"@@copy {ranges(keep)}", ""]
    by_reason = {}
    for n, r in drop.items():
        by_reason.setdefault(r, []).append(n)
    body.append("<!--map")
    for r, ns in by_reason.items():
        body.append(f"del {ranges(sorted(ns))} | {r}")
    body.append("-->")
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text("\n".join(body) + "\n", "utf-8")
    print(f"[{i}] 생성: 원본 {len(lines)}줄 중 {len(drop)}줄 제외")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    for a in args:
        make(a, force="--force" in sys.argv)
