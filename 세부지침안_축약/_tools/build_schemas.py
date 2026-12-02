# -*- coding: utf-8 -*-
"""출력 스키마 생성.

python -X utf8 -I output/지침_축약/_tools/build_schemas.py

- "출력 형식" 장이 있는 지침: 장 안의 산출물(굵은 제목 + 표 머리행, 또는 "제목 — 열 / 열")을 읽어
  schemas/<ID>.json 을 만든다. 열 이름은 원문 그대로 쓰고, 값 형식은 원문에 없으므로 정하지 않는다.
  "미확정 사항" → _common.json#/$defs/open_issue, "연도 정보"·"요소별 공통 칸" → element_common.
- 출력 형식 장이 없는 지침: 파일을 만들지 않는다. manifest에서 schemas/_part_return.json(하네스 반환 형식)을
  가리키고 [확인 필요]로 표시한다 (build_manifest.py).
- B02.json 처럼 손으로 만든 스키마(x-status: 제안)는 덮어쓰지 않는다.
"""
import json
import re
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
SCHEMAS = BASE / "schemas"


def section(md, title):
    m = re.search(rf"^##\s*\d*\.?\s*{title}.*?$(.*?)(?=^##\s|\Z)", md, re.M | re.S)
    return m.group(1) if m else ""


def cells(row):
    return [c.strip() for c in row.strip().strip("|").split("|")]


def parse_items(sec):
    lines = [l.rstrip() for l in sec.splitlines()]
    items = []
    for k, ln in enumerate(lines):
        s = ln.strip()
        if not s or s.startswith("|") or s.startswith("-"):
            continue
        is_title = s.startswith("**") or re.match(r"^\d+(?:-\d+)?\.\s", s)
        if not is_title:
            continue
        plain = s.replace("**", "")
        head, _, rest = plain.partition("—")
        m = re.match(r"^(\d+(?:-\d+)?\.\s*)?(.+?)\s*(?:\((.*)\))?\s*$", head.strip())
        if not m:
            continue
        name = m.group(2).strip()
        note = (m.group(3) or "").strip()
        cols = []
        if rest.strip():
            rest = rest.strip()
            cols = [c.strip() for c in (rest.split(" / ") if " / " in rest else rest.split(", ")) if c.strip()]
            if len(cols) == 1 and len(cols[0]) > 12:      # 열이 아니라 설명 문장
                note = (note + " " + cols[0]).strip()
                cols = []
        else:
            for nxt in lines[k + 1:k + 4]:
                if nxt.strip().startswith("|"):
                    cols = [c for c in cells(nxt) if c]
                    break
                if nxt.strip():
                    break
        items.append({"name": name, "note": note, "cols": cols})
    return items


def item_schema(it):
    n = it["name"]
    desc = (it["note"] + " ").strip() or None
    if "미확정" in n:
        s = {"type": "array", "items": {"$ref": "_common.json#/$defs/open_issue"}}
    elif "연도 정보" in n or "요소별 공통" in n:
        s = {"type": "array", "items": {"allOf": [{"$ref": "_common.json#/$defs/element_common"}],
                                        "properties": {c: {"description": "원문 열"} for c in it["cols"]}}}
    elif it["cols"]:
        s = {"type": "array", "items": {"type": "object",
                                        "properties": {c: {"description": "원문 열 (값 형식은 원문에 없음)"} for c in it["cols"]},
                                        "x-columns": it["cols"]}}
    else:
        s = {"description": "원문에 열 구성이 없음 — 형식 [확인 필요]"}
    if desc:
        s["x-note"] = desc
    return s


def main():
    manifest = json.loads((BASE / "manifest.json").read_text("utf-8"))
    made, skipped = [], []
    for g in manifest["guidelines"]:
        path = SCHEMAS / f"{g['id']}.json"
        if path.exists() and json.loads(path.read_text("utf-8")).get("x-status") == "제안":
            skipped.append(g["id"])
            continue
        if not g["has_output_section"]:
            continue
        md = (BASE / g["prompt_file"]).read_text("utf-8")
        items = parse_items(section(md, "출력 형식"))
        if not items:
            continue
        schema = {
            "$schema": "https://json-schema.org/draft/2020-12/schema",
            "$id": f"schemas/{g['id']}.json",
            "title": f"{g['id']} {g['title']} — 산출물",
            "description": "원본 '출력 형식' 장에서 자동 생성. 산출물 이름과 열 이름은 원문 그대로. "
                           "값 형식(숫자·문자 등)과 필수 여부는 원문에 없어 정하지 않음 [확인 필요].",
            "x-status": "원문 기반",
            "x-source": g["source_file"],
            "type": "object",
            "properties": {it["name"]: item_schema(it) for it in items},
        }
        path.write_text(json.dumps(schema, ensure_ascii=False, indent=2) + "\n", "utf-8")
        made.append(f"{g['id']}({len(items)})")
    print("생성:", " ".join(made))
    print("손으로 만든 스키마 유지:", " ".join(skipped))


if __name__ == "__main__":
    main()
