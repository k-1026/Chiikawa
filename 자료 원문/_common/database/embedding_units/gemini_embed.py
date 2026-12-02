# 사용 예 (자료 원문/_common/database/embedding_units 에서):
#   KB_ENV_NAME=.supabase_kb_prod.env python -X utf8 gemini_embed.py detect           # 웹이 쓰는 모델 확인 (기존 조각으로 유사도 1.0)
#   KB_ENV_NAME=.supabase_kb_prod.env python -X utf8 gemini_embed.py apply gemini-embedding-001   # 임베딩 빈 묶음 채움
#   KB_ENV_NAME=.supabase_kb_prod.env python -X utf8 gemini_embed.py chunks gemini-embedding-001  # 임베딩 빈·옛 청크 채움 (50개마다 저장)
#   KB_ENV_NAME=.supabase_kb_prod.env python -X utf8 gemini_embed.py search gemini-embedding-001 "질문"
# 비밀값은 ~/<KB_ENV_NAME> 파일(SUPABASE_DB_URL, GEMINI_API_KEY)에서만 읽고 출력하지 않는다 (kbrun.py).
# Gemini 무료 한도: 프로젝트·모델당 하루 1,000건(배치 안 항목마다 1건).
# -*- coding: utf-8 -*-
"""kb 임베딩 (2026-12-02 운영 DB에 실제로 쓴 스크립트) — kb.embedding_units·kb.knowledge_chunks — 웹(데모_v06 rgh.py)과 같은 방식: google-genai embed_content,
task_type RETRIEVAL_DOCUMENT, output_dimensionality 768, 길이 1로 정규화.
python gemini_embed.py detect            # 기존 daesatu.knowledge_chunks 로 웹이 쓰는 모델 찾기 (읽기만)
python gemini_embed.py apply <model>     # 110개 임베딩 만들어 kb.embedding_units 에 채움 (embedding·model 칸만)
python gemini_embed.py search <model> "질문"   # kb.search_units 로 검색해 보기 (읽기만)
kbrun.py 의 load_env 로 비밀값을 읽는다 (KB_ENV_NAME).
"""
import os, re, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE, "kbrun.py"), encoding="utf-8").read().split("def main")[0])  # ENV, load_env, scrub, conn
load_env()
from google import genai  # noqa: E402
from google.genai import types  # noqa: E402

DIM = 768
CLIENT = genai.Client(api_key=os.environ["GEMINI_API_KEY"])


def embed(model, texts, task):
    out = []
    for i in range(0, len(texts), 10):
        for attempt in range(6):
            try:
                res = CLIENT.models.embed_content(model=model, contents=texts[i:i + 10],
                                                  config=types.EmbedContentConfig(task_type=task, output_dimensionality=DIM))
                out += [e.values for e in res.embeddings]
                break
            except Exception as e:  # noqa
                if attempt == 5:
                    raise
                print("  재시도", attempt + 1, scrub(str(e))[:160])
                time.sleep(10 * (attempt + 1))
        time.sleep(1)
    a = np.asarray(out, dtype=np.float32)
    return a / np.linalg.norm(a, axis=1, keepdims=True)


def vec(s):
    return np.asarray([float(x) for x in s.strip("[]").split(",")], dtype=np.float32)


cmd = sys.argv[1]
if cmd == "detect":
    with conn() as c, c.cursor() as cur:
        cur.execute("select source,file,heading,text,embedding::text from daesatu.knowledge_chunks order by id limit 3")
        rows = cur.fetchall()
    texts = [f"[{s} | {f} | {h}]\n{t}" for s, f, h, t, _ in rows]
    stored = np.stack([vec(e) for *_, e in rows])
    cands = sys.argv[2:] or ["gemini-embedding-001", "text-embedding-004", "gemini-embedding-exp-03-07"]
    for m in cands:
        try:
            got = embed(m, texts, "RETRIEVAL_DOCUMENT")
            sims = (got * stored).sum(1)
            print(f"{m}: 유사도 {np.round(sims, 4).tolist()}")
        except Exception as e:  # noqa
            print(f"{m}: 사용 불가 — {scrub(str(e))[:150]}")
elif cmd == "apply":
    model = sys.argv[2]
    with conn() as c, c.cursor() as cur:
        cur.execute("select unit_id, embed_text, embed_text_hash from kb.embedding_units where embedding is null order by unit_id")
        rows = cur.fetchall()
        print("묶음", len(rows), "개 임베딩 생성 중 ...")
        emb = embed(model, [r[1] for r in rows], "RETRIEVAL_DOCUMENT")
        n = 0
        for (uid, _, h), v in zip(rows, emb):
            cur.execute("update kb.embedding_units set embedding = %s::extensions.vector, model = %s "
                        "where unit_id = %s and embed_text_hash = %s",
                        ("[" + ",".join(f"{x:.7f}" for x in v) + "]", model, uid, h))
            n += cur.rowcount
        print("채운 행", n)
        if n != len(rows):
            raise SystemExit("건수가 맞지 않아 되돌림")
        c.commit()
elif cmd == "chunks":
    # kb.knowledge_chunks: 입력 = short_title + 줄바꿈 + text_original (embedding_input_hash 와 같은 식)
    model = sys.argv[2]
    with conn() as c, c.cursor() as cur:
        cur.execute("select chunk_id, short_title || E'\\n' || text_original, embedding_input_hash "
                    "from kb.knowledge_chunks where embedding is null or embedded_text_hash is distinct from embedding_input_hash order by chunk_id")
        rows = cur.fetchall()
        print("청크", len(rows), "개 임베딩 생성 중 ...", flush=True)
        n = 0
        # 하루 한도에 걸려도 그때까지 만든 것은 남도록 50개마다 커밋한다 (다시 실행하면 빈 것만 이어서 함)
        for i in range(0, len(rows), 50):
            part = rows[i:i + 50]
            try:
                emb = embed(model, [r[1] for r in part], "RETRIEVAL_DOCUMENT")
            except Exception as e:  # noqa
                print("멈춤:", re.findall(r"quotaId.: .([A-Za-z-]+)", str(e)), re.findall(r"retryDelay.: .([0-9]+s)", str(e)))
                break
            for (cid, _, h), v in zip(part, emb):
                cur.execute("update kb.knowledge_chunks set embedding = %s::extensions.vector, embedding_model = %s, "
                            "embedded_text_hash = %s where chunk_id = %s and embedding_input_hash = %s",
                            ("[" + ",".join(f"{x:.7f}" for x in v) + "]", model, h, cid, h))
                n += cur.rowcount
            c.commit()
            print("  누적", n, flush=True)
        print("채운 행", n, "/", len(rows))
elif cmd == "search":
    model, q = sys.argv[2], sys.argv[3]
    qv = embed(model, [q], "RETRIEVAL_QUERY")[0]
    with conn() as c, c.cursor() as cur:
        cur.execute("select * from kb.search_units(%s::extensions.vector, false, 5)",
                    ("[" + ",".join(f"{x:.7f}" for x in qv) + "]",))
        cols = [d.name for d in cur.description]
        for r in cur.fetchall():
            d = dict(zip(cols, r))
            print({k: (str(v)[:90] if isinstance(v, str) else v) for k, v in d.items() if k in ("unit_id", "score", "similarity", "distance", "source_id", "usable_as_fact", "embed_text", "chunk_ids")})
