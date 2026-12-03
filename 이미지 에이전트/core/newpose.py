"""새 자세 만들기 — 자세 라이브러리(D파트 시트 24자세)에 없는 자세를 D파트 시트 고정값으로 그린다.

흐름: 캐릭터 고정값(design/mascot_spec/character_lock.json) + 승인 기준 그림 4장 + 요청 자세
  → 나노 바나나로 흰 배경 단독 전신 1장
  → 코드 점검(흰 배경·전신이 잘리지 않음·캐릭터 한 덩어리)
  → AI 눈 점검(안테나 2개·귀·주둥이·리본/배 무늬·패드·손가락·이빨·글자 … 시트 체크리스트)
  → 틀린 항목을 이유와 함께 프롬프트에 붙여 다시 그림 (기본 3번까지)
  → 통과하면 배경을 지워 자세 라이브러리(custom.json)에 "AI 생성 — 사람 확인 필요"로 추가.

AI 그림은 시트와 픽셀 단위로 같다고 보장하지 않는다. 최종 사용 전에 사람이 D01 기준으로 한 번 본다.

실행:  python agent.py new-pose 대키미 "두 손으로 큰 별을 머리 위로 들고 웃음"
       python agent.py new-pose 외지몽 "옆으로 앉아 손 흔들기" --dry-run   (프롬프트만 보기, 요금 없음)
"""
import io
import json
import re
import time
from collections import deque
from pathlib import Path

from PIL import Image

from . import config, library, render

SPEC_DIR = config.ROOT / "design" / "mascot_spec"
LOCK_JSON = SPEC_DIR / "character_lock.json"
CUSTOM_DIR = library.LIB_DIR / "custom"
CUSTOM_JSON = library.LIB_DIR / "custom.json"
OUT_DIR = config.ROOT / "outputs" / "new_poses"

ALIASES = {"대키미": "대키미", "daekimi": "대키미", "dk": "대키미",
           "외지몽": "외지몽", "oejimong": "외지몽", "ojm": "외지몽"}
COUNTS = {"characters": 1, "antenna_stalks": 2, "antenna_balls": 2, "arms": 2, "legs": 2, "tails": 1, "ears": 2}
COUNT_KO = {"characters": "캐릭터 수", "antenna_stalks": "안테나 줄기", "antenna_balls": "안테나 구슬",
            "arms": "팔", "legs": "다리", "tails": "꼬리", "ears": "귀"}


class PoseError(RuntimeError):
    pass


def lock() -> dict:
    return json.loads(LOCK_JSON.read_text(encoding="utf-8"))


def character(name: str) -> str:
    ch = ALIASES.get(str(name or "").strip().lower()) or ALIASES.get(str(name or "").strip())
    if not ch:
        raise PoseError(f"캐릭터는 대키미 또는 외지몽만 됩니다: {name!r}")
    return ch


def _matches(pose: str, words: list[str]) -> bool:
    low = pose.lower()
    return any(w.lower() in low for w in words)


def fangs_ok(ch: str, pose: str) -> bool:
    return _matches(pose, lock()["characters"][ch].get("fangs_allowed_when", []))


def ref_files(ch: str) -> list[tuple[Path, str]]:
    return [(SPEC_DIR / r["file"], r["role"]) for r in lock()["characters"][ch]["refs"]]


def _png(path: Path, side: int = 1024) -> bytes:
    im = Image.open(path).convert("RGB")
    im.thumbnail((side, side), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


def build_prompt(ch: str, pose: str, props: str = "", feedback: list[str] | None = None) -> str:
    L = lock()
    c, k = L["common"], L["characters"][ch]
    other = "외지몽" if ch == "대키미" else "대키미"
    refs = "\n".join(f"  Image {i + 1}: {role}" for i, (_, role) in enumerate(ref_files(ch)))
    parts = [
        f"TASK: Draw the existing mascot {k['summary']} in a NEW pose. Same character, same art style "
        "(soft matte 3D toy figure, like the references), only the pose and expression change.",
        "ATTACHED REFERENCES (same character):\n" + refs +
        "\nImage 1 has priority for identity. Never draw the reference sheets' text labels.",
        "IDENTITY: " + c["identity"],
        "COLORS: " + k["colors"],
        "PROPORTIONS (total height 100): " + k["proportions"],
        "EARS: " + k["ears"],
        "ANTENNAE: " + c["antennae"] + " " + k["antennae"],
        "TAIL: " + k["tail"],
    ]
    if "ribbon" in k:
        parts.append("TAIL RIBBON (always on): " + k["ribbon"])
    if "belly" in k:
        parts.append("BELLY: " + k["belly"])
    if "no_ribbon" in k:
        parts.append(k["no_ribbon"])
    parts += [
        "EYES: " + c["eyes"],
        "MOUTH: " + c["mouth"] + (" This pose MAY show two tiny upper fangs." if fangs_ok(ch, pose) else " No teeth in this pose."),
        "BLUSH: " + c["blush"],
        "BODY & LIMBS: " + c["body"],
        "JELLY PADS: " + c["pads"] + " " + k["pads"],
        "SKIN: " + c["skin"],
        f"DO NOT MIX: {c['mixing']} (This is {ch}, not {other}.)",
        "POSE NOTES: " + k["pose_notes"],
        "EFFECTS: " + c["effects"],
        f"REQUESTED POSE / EXPRESSION (Korean or English): \"{pose}\". Interpret it with this character's short round limbs; "
        "keep body proportions; if a body part is hidden by the pose, simply hide it.",
    ]
    if props:
        parts.append(f"PROPS: {props}")
    parts.append(L["output"]["with_props" if props else "single"])
    if feedback:
        parts.append("THE PREVIOUS ATTEMPT WAS REJECTED. FIX ALL OF THESE PROBLEMS:\n" + "\n".join(f"- {f}" for f in feedback))
    return "\n\n".join(parts)


# ------------------------------------------------------------------ 코드 점검 (AI 없이)
def code_checks(png: bytes) -> tuple[list[dict], Image.Image | None]:
    """흰 배경인지, 전신이 잘리지 않았는지, 캐릭터가 한 덩어리인지. 반환: (실패 목록, 배경 지운 그림)"""
    from .cutout import remove_white_bg
    fails = []
    im = Image.open(io.BytesIO(png)).convert("RGB")
    w, h = im.size
    g = im.convert("L")
    bw = max(2, min(w, h) // 50)
    border = [g.crop(b) for b in ((0, 0, w, bw), (0, h - bw, w, h), (0, 0, bw, h), (w - bw, 0, w, h))]
    light = sum(sum(1 for v in b.getdata() if v > 225) for b in border) / sum(b.width * b.height for b in border)
    if light < 0.85:
        fails.append({"id": "code_bg", "ko": "흰 배경 아님",
                      "fix": "Use a plain pure white background with no scenery or floor."})
    cut = remove_white_bg(im)
    a = cut.getchannel("A")
    box = a.point(lambda v: 255 if v > 40 else 0).getbbox()
    if not box:
        return fails + [{"id": "code_empty", "ko": "캐릭터가 안 보임", "fix": "Draw the full character clearly."}], None
    m = max(2, int(min(w, h) * 0.006))
    if box[0] <= m or box[1] <= m or box[2] >= w - m or box[3] >= h - m:
        fails.append({"id": "code_crop", "ko": "몸 일부가 그림 밖으로 잘림",
                      "fix": "Show the WHOLE body with margin: both antenna balls, both feet and the whole tail inside the frame."})
    # 큰 덩어리 수 (반짝이·zzz 같은 작은 표시는 무시)
    k = max(1, min(w, h) // 200)
    sm = a.resize((w // k, h // k))
    sw, sh = sm.size
    px = sm.load()
    seen = bytearray(sw * sh)
    sizes = []
    for y in range(sh):
        for x in range(sw):
            if px[x, y] > 40 and not seen[y * sw + x]:
                q, n = deque([(x, y)]), 0
                seen[y * sw + x] = 1
                while q:
                    cx, cy = q.popleft()
                    n += 1
                    for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                        if 0 <= nx < sw and 0 <= ny < sh and px[nx, ny] > 40 and not seen[ny * sw + nx]:
                            seen[ny * sw + nx] = 1
                            q.append((nx, ny))
                sizes.append(n)
    sizes.sort(reverse=True)
    if len(sizes) > 1 and sizes[1] > sizes[0] * 0.15:
        fails.append({"id": "code_multi", "ko": "큰 덩어리가 둘 이상(캐릭터 2명 또는 떨어진 물체)",
                      "fix": "Exactly ONE character and nothing large floating apart from it."})
    return fails, cut.crop(box)


# ------------------------------------------------------------------ AI 눈 점검
def _ask_vision(images: list[bytes], question: str) -> dict:
    from google import genai
    from google.genai import types
    client = genai.Client(api_key=config.GEMINI_API_KEY)
    parts = [types.Part.from_bytes(data=b, mime_type="image/png") for b in images] + [question]
    last = None
    for model in [config.GEMINI_MODEL, *config.GEMINI_FALLBACK_MODELS]:
        try:
            r = client.models.generate_content(
                model=model, contents=parts,
                config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0))
            return json.loads(r.text or "{}", strict=False)
        except Exception as e:
            last = e
            continue
    raise PoseError(f"AI 눈 점검 실패: {str(last)[:120]}")


def checklist(ch: str, pose: str) -> list[dict]:
    L = lock()
    items = []
    for x in L["common_checks"] + L["characters"][ch]["checks"]:
        if x.get("skip_if_fangs_allowed") and fangs_ok(ch, pose):
            continue
        items.append({**x, "q": x["q"].replace("{pose}", pose)})
    return items


def vision_checks(png: bytes, ch: str, pose: str) -> tuple[list[dict], dict]:
    """시트 체크리스트를 AI 에게 묻는다. 그림 1 = 만든 그림, 그림 2 = 승인 정면. 반환: (실패 목록, 원 답)"""
    items = checklist(ch, pose)
    ref = _png(ref_files(ch)[0][0], 768)
    q = ("You are a strict QA inspector for a mascot character design. IMAGE 1 is a newly generated image. "
         "IMAGE 2 is the approved reference of the same character. Inspect IMAGE 1 carefully, zoom into small parts "
         "(antenna tips, hands, feet, tail, eyes). Count physically, do not assume.\n"
         "Return ONE JSON object:\n"
         '{"counts": {"characters": n, "antenna_stalks": n, "antenna_balls": n, "arms": n, "legs": n, "tails": n, "ears": n}, '
         '"checks": {"<id>": {"ok": true/false, "why": "short reason in Korean"}}}\n'
         "Count only what is visible; if a limb/ear/tail is hidden behind the body, still count it if its presence is clear from the pose, "
         "otherwise write the visible number and mention it in why.\nChecks:\n" +
         "\n".join(f'- {x["id"]}: {x["q"]}' for x in items))
    ans = _ask_vision([png, ref], q)
    fails = []
    counts = ans.get("counts") or {}
    for key, want in COUNTS.items():
        got = counts.get(key)
        if isinstance(got, (int, float)) and int(got) != want:
            # 꼬리·팔·다리는 자세 때문에 가려질 수 있다 → 적게 보이는 건 봐주고, 많으면 실패
            if key in ("tails", "arms", "legs", "ears") and int(got) < want:
                continue
            fails.append({"id": "count_" + key, "ko": f"{COUNT_KO[key]} {int(got)}개 (정답 {want}개)",
                          "fix": f"There must be exactly {want} {key.replace('_', ' ')} (you drew {int(got)})."})
    res = ans.get("checks") or {}
    for x in items:
        r = res.get(x["id"])
        if isinstance(r, dict) and r.get("ok") is False:
            fails.append({"id": x["id"], "ko": f"{x['ko']} — {r.get('why', '')}".strip(" —"),
                          "fix": f"{x['q']} → must be YES. Problem seen: {r.get('why', '')}"})
    return fails, ans


# ------------------------------------------------------------------ 라이브러리 저장
def load_custom() -> list[dict]:
    if not CUSTOM_JSON.exists():
        return []
    return json.loads(CUSTOM_JSON.read_text(encoding="utf-8"))


def _slug(text: str) -> str:
    s = re.sub(r"[^0-9A-Za-z가-힣]+", "", text)[:16]
    return s or "pose"


def add_to_library(cut: Image.Image, ch: str, pose: str, tags: list[str], report: dict, name: str = "") -> dict:
    key = lock()["characters"][ch]["key"]
    CUSTOM_DIR.mkdir(parents=True, exist_ok=True)
    items = load_custom()
    n = 1 + sum(1 for x in items if x["character"] == ch)
    pid = f"{key}_new_{n:02d}"
    fn = CUSTOM_DIR / f"{pid}_{_slug(name or pose)}.png"
    if max(cut.size) < 900:
        s = 900 / max(cut.size)
        cut = cut.resize((round(cut.width * s), round(cut.height * s)), Image.LANCZOS)
    cut.save(fn)
    item = {"id": pid, "character": ch, "name": name or pose[:20], "tags": tags or ["새자세"],
            "file": fn.relative_to(config.ROOT).as_posix(), "status": "AI 생성 — 사람 확인 필요(D01 기준)",
            "size": list(cut.size), "source": "new-pose (시트 고정값 + 승인 기준 그림)", "pose": pose,
            "face": library.face_box(fn), "checks": report}
    items.append(item)
    CUSTOM_JSON.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
    return item


# ------------------------------------------------------------------ 본체
def make(char_name: str, pose: str, props: str = "", tags: list[str] | None = None, name: str = "",
         tries: int = 3, stage: str = "final", ratio: str = "3:4", save: bool = True, log=print) -> dict:
    """새 자세 1장. 반환: {ok, item(라이브러리 항목) 또는 None, best(가장 나은 시도 파일), attempts[...], folder}"""
    ch = character(char_name)
    pose = str(pose or "").strip()
    if not pose:
        raise PoseError("어떤 자세인지 적어 주세요 (예: 두 손으로 별을 들고 웃음).")
    if not config.GEMINI_API_KEY:
        raise PoseError("Gemini 키가 없어 새 자세를 그릴 수 없어요 (python agent.py setup).")
    folder = OUT_DIR / f"{time.strftime('%Y%m%d_%H%M%S')}_{lock()['characters'][ch]['key']}_{_slug(pose)}"
    folder.mkdir(parents=True, exist_ok=True)
    refs = [_png(p) for p, _ in ref_files(ch)]
    feedback, attempts, best = [], [], None
    for k in range(1, max(1, tries) + 1):
        prompt = build_prompt(ch, pose, props, feedback)
        (folder / f"try{k}_prompt.txt").write_text(prompt, encoding="utf-8")
        log(f"  [{k}/{tries}] {ch} '{pose}' 그리는 중…")
        png, model = render.gemini_generate(prompt, ratio, stage, images=refs)
        raw = folder / f"try{k}.png"
        raw.write_bytes(png)
        fails, cut = code_checks(png)
        vfails, ans = ([], {})
        if cut is not None:
            try:
                vfails, ans = vision_checks(png, ch, pose)
            except PoseError as e:
                vfails = [{"id": "vision_error", "ko": str(e), "fix": ""}]
        fails += vfails
        rec = {"try": k, "file": raw.name, "model": model, "fails": [f["ko"] for f in fails], "vision": ans}
        attempts.append(rec)
        (folder / "report.json").write_text(json.dumps(attempts, ensure_ascii=False, indent=1), encoding="utf-8")
        if best is None or len(fails) < len(best[1]):
            best = (raw, fails, cut)
        if not fails:
            log(f"  [{k}/{tries}] 점검 통과")
            item = add_to_library(cut, ch, pose, tags or [], {"try": k, "model": model, "passed": True}, name) if save else None
            if cut is not None:
                cut.save(folder / "final_cutout.png")
            return {"ok": True, "item": item, "best": str(raw), "attempts": attempts, "folder": str(folder)}
        log(f"  [{k}/{tries}] 다시 그림 — " + " / ".join(f["ko"] for f in fails))
        feedback = [f["fix"] for f in fails if f.get("fix")]
    return {"ok": False, "item": None, "best": str(best[0]) if best else "", "attempts": attempts, "folder": str(folder),
            "fails": [f["ko"] for f in (best[1] if best else [])]}


def dry_run(char_name: str, pose: str, props: str = "") -> str:
    """요금 없이 프롬프트·첨부 그림·점검 항목만 보여 준다."""
    ch = character(char_name)
    lines = [build_prompt(ch, pose, props), "", "— 첨부 기준 그림 —"]
    for p, role in ref_files(ch):
        lines.append(f"  {'OK ' if p.exists() else '없음'} {p.relative_to(config.ROOT).as_posix()}  ({role[:40]}…)")
    lines += ["", "— AI 눈 점검 항목 —"] + [f"  · {x['ko']}" for x in checklist(ch, pose)]
    lines += ["  · 코드 점검: 흰 배경 / 전신 안 잘림 / 캐릭터 한 덩어리",
              "  · 개수 점검: " + ", ".join(f"{COUNT_KO[k]} {v}" for k, v in COUNTS.items())]
    return "\n".join(lines)
