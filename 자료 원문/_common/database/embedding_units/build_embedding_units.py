# -*- coding: utf-8 -*-
"""knowledge_chunks → embedding_units (청크는 다시 자르지 않고 묶기만 한다).

python -X utf8 -I output/rag/build_embedding_units.py                 # 묶음만 (embedding: null)
python -X utf8 -I output/rag/build_embedding_units.py --sql-out units.sql   # 적재용 upsert SQL도 생성
python -X utf8 -I output/rag/build_embedding_units.py --embed --model <모델명>  # API로 임베딩 (키는 환경변수)

입력: king 브랜치 `자료 원문/hyunhee_D_통합표_원문DB/잡다한거/` 의 knowledge_chunks.csv, source_sections.csv,
      source_documents.csv 를 `git show` 로 읽는다 (--data-dir 로 로컬 폴더를 줄 수도 있음).

묶음 규칙
- 같은 source_id → 같은 source_block_id → 같은 approval_status 인 청크끼리, order_no 순서.
- 승인 상태가 다른 청크는 절대 한 묶음에 넣지 않는다. pending 청크는 묶지 않는다(사용 금지).
- 목표 길이 500~1000자(embed_text 기준). 1000자를 넘으면 블록 안에서 나눈다. 겹치기 없음.
  블록 경계를 넘지 않으므로 블록이 작으면 500자보다 짧은 묶음도 생긴다(규칙상 정상).
- embed_text = 원문 제목 + 블록 제목 + 청크마다 (short_title + search_context + text_original).
- unit_id = EMB-<source_block_id>-<NN>: 같은 블록 안에서 첫 청크 order_no 순으로 번호. 같은 입력이면 항상 같다.
- chunk_input_hashes: 청크마다 md5(short_title + "\\n" + text_original) — DB의 knowledge_chunks.embedding_input_hash 와
  같은 식. 적재 뒤 청크 본문이 바뀌면 검색 함수가 그 묶음을 빼서 옛 임베딩을 쓰지 않는다.
"""
import argparse
import csv
import hashlib
import io
import json
import os
import subprocess
import sys
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True).stdout.strip())  # 이 폴더가 든 저장소
REF = "origin/king"
PKG = "자료 원문/hyunhee_D_통합표_원문DB/잡다한거"
DIM = 768                      # migrations 20261130000001 의 knowledge_chunks.embedding 과 같은 차원
MAX_CHARS, MIN_CHARS = 1000, 500
STATUS_ORDER = ["approved", "reference_only", "internal"]   # pending 은 제외


def read_csv(name, data_dir=None):
    if data_dir:
        text = (Path(data_dir) / name).read_text("utf-8-sig")
    else:
        text = subprocess.run(["git", "-C", str(REPO), "show", f"{REF}:{PKG}/{name}"],
                              capture_output=True, check=True).stdout.decode("utf-8-sig")
    return list(csv.DictReader(io.StringIO(text)))


def md5(s):
    return hashlib.md5(s.encode("utf-8")).hexdigest()


def chunk_piece(c):
    parts = [c["short_title"].strip()]
    if c.get("search_context", "").strip():
        parts.append(c["search_context"].strip())
    parts.append(c["text_original"].strip())
    return "\n".join(parts)


def build(chunks, sections, sources):
    sec_title = {s["section_id"]: s["title"] for s in sections}
    src_title = {s["source_id"]: s["title"] for s in sources}
    excluded = [c for c in chunks if c["approval_status"] not in STATUS_ORDER]
    groups = defaultdict(list)
    for c in chunks:
        if c["approval_status"] in STATUS_ORDER:
            groups[(c["source_id"], c["source_block_id"], c["approval_status"])].append(c)

    pieces = []      # (block, first_order, unit dict without id)
    for (sid, bid, status), cs in groups.items():
        cs.sort(key=lambda c: (int(c["order_no"]), c["chunk_id"]))
        header = f"{src_title.get(sid, sid)}\n{sec_title.get(bid, bid)}"
        cur = []

        def flush():
            if not cur:
                return
            text = header + "\n\n" + "\n\n".join(chunk_piece(c) for c in cur)
            pieces.append((bid, int(cur[0]["order_no"]), {
                "source_id": sid,
                "source_block_id": bid,
                "chunk_ids": [c["chunk_id"] for c in cur],
                "chunk_input_hashes": [md5(c["short_title"] + "\n" + c["text_original"]) for c in cur],
                "approval_status": status,
                "char_count": len(text),
                "embed_text": text,
            }))

        for c in cs:
            trial = header + "\n\n" + "\n\n".join(chunk_piece(x) for x in cur + [c])
            if cur and len(trial) > MAX_CHARS:
                flush()
                cur = []
            cur.append(c)
        flush()

    units = []
    by_block = defaultdict(list)
    for bid, first, u in pieces:
        by_block[bid].append((first, STATUS_ORDER.index(u["approval_status"]), u))
    for bid in sorted(by_block):
        for n, (_, _, u) in enumerate(sorted(by_block[bid], key=lambda t: (t[0], t[1], t[2]["chunk_ids"][0])), 1):
            u = {"unit_id": f"EMB-{bid}-{n:02d}", **u, "embed_text_hash": md5(u["embed_text"]),
                 "model": None, "embedding": None}
            units.append(u)
    return units, excluded


def embed(units, model):
    """OpenAI 호환 /v1/embeddings. 키·주소는 환경변수로만 받는다 (파일에 쓰지 않음)."""
    key = os.environ.get("EMBEDDING_API_KEY")
    url = os.environ.get("EMBEDDING_API_URL", "https://api.openai.com/v1/embeddings")
    if not key:
        sys.exit("EMBEDDING_API_KEY 환경변수가 없습니다.")
    for i in range(0, len(units), 32):
        batch = units[i:i + 32]
        body = json.dumps({"model": model, "input": [u["embed_text"] for u in batch], "dimensions": DIM}).encode()
        req = urllib.request.Request(url, data=body, headers={"Authorization": f"Bearer {key}",
                                                               "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=120) as r:
            data = json.load(r)["data"]
        for u, d in zip(batch, sorted(data, key=lambda d: d["index"])):
            if len(d["embedding"]) != DIM:
                sys.exit(f"차원 불일치: {len(d['embedding'])} (SQL은 {DIM})")
            u["embedding"], u["model"] = d["embedding"], model


def sql_literal(v):
    if v is None:
        return "null"
    if isinstance(v, list):
        return "array[" + ",".join(sql_literal(x) for x in v) + "]::text[]"
    return "'" + str(v).replace("'", "''") + "'"


def write_sql(units, path):
    rows = []
    for u in units:
        emb = "null" if u["embedding"] is None else "'[" + ",".join(f"{x:.7f}" for x in u["embedding"]) + "]'::extensions.vector"
        rows.append("(" + ", ".join([sql_literal(u["unit_id"]), sql_literal(u["source_id"]), sql_literal(u["source_block_id"]),
                                     sql_literal(u["chunk_ids"]), sql_literal(u["chunk_input_hashes"]),
                                     sql_literal(u["approval_status"]), sql_literal(u["embed_text"]), str(u["char_count"]),
                                     sql_literal(u["embed_text_hash"]), sql_literal(u["model"]), emb]) + ")")
    sql = ["-- build_embedding_units.py 가 만든 데이터. service_role 로 실행. 지우지 않고 upsert 만 한다.", "begin;",
           "insert into kb.embedding_units (unit_id, source_id, source_block_id, chunk_ids, chunk_input_hashes,",
           "  approval_status, embed_text, char_count, embed_text_hash, model, embedding) values",
           ",\n".join(rows),
           "on conflict (unit_id) do update set source_id = excluded.source_id, source_block_id = excluded.source_block_id,",
           "  chunk_ids = excluded.chunk_ids, chunk_input_hashes = excluded.chunk_input_hashes,",
           "  approval_status = excluded.approval_status, embed_text = excluded.embed_text, char_count = excluded.char_count,",
           "  embed_text_hash = excluded.embed_text_hash, model = excluded.model, embedding = excluded.embedding;",
           "commit;"]
    Path(path).write_text("\n".join(sql) + "\n", "utf-8")


def summary(units, excluded, total):
    lens = sorted(u["char_count"] for u in units)
    q = lambda p: lens[min(len(lens) - 1, int(p * len(lens)))]
    print(f"청크 {total}개 → 묶음 {len(units)}개 (묶인 청크 {sum(len(u['chunk_ids']) for u in units)}개)")
    print(f"길이(embed_text): 최소 {lens[0]} · 25% {q(.25)} · 중간 {q(.5)} · 75% {q(.75)} · 최대 {lens[-1]}")
    bands = Counter("<500" if l < MIN_CHARS else ("500~1000" if l <= MAX_CHARS else ">1000") for l in lens)
    print("길이 구간:", dict(bands), "(>1000은 청크 하나가 이미 긴 경우뿐)")
    print("승인 상태별 묶음:", dict(Counter(u["approval_status"] for u in units)))
    print("묶음당 청크 수:", dict(sorted(Counter(len(u["chunk_ids"]) for u in units).items())))
    print(f"제외된 청크 {len(excluded)}개:", ", ".join(f"{c['chunk_id']}({c['approval_status']})" for c in excluded))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", help="CSV 폴더 (없으면 git show origin/king)")
    ap.add_argument("--out", default=str(HERE / "embedding_units.jsonl"))
    ap.add_argument("--sql-out")
    ap.add_argument("--embed", action="store_true")
    ap.add_argument("--model", help="--embed 때 필수. 레코드마다 기록된다")
    a = ap.parse_args()
    chunks = read_csv("knowledge_chunks.csv", a.data_dir)
    units, excluded = build(chunks, read_csv("source_sections.csv", a.data_dir), read_csv("source_documents.csv", a.data_dir))
    if a.embed:
        if not a.model:
            sys.exit("--embed 에는 --model 이 필요합니다 (차원은 768).")
        embed(units, a.model)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        for u in units:
            f.write(json.dumps(u, ensure_ascii=False) + "\n")
    if a.sql_out:
        write_sql(units, a.sql_out)
    summary(units, excluded, len(chunks))


if __name__ == "__main__":
    main()
