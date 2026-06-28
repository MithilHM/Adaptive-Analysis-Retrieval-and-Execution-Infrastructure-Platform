#!/usr/bin/env python3
"""Offline RAG benchmark — the rigorous counterpart to the live /rag/compare.

Pipeline (RAGAS-style, no manual labelling needed):
  1. Build a SYNTHETIC GOLDEN SET from your corpus: sample chunks, and for each ask
     Gemini to generate a (question, ground-truth answer) grounded in that chunk.
  2. For each question, call the retrieval service's /api/v1/rag/compare so every RAG
     architecture answers it (the endpoint also returns the reference-free RAG triad).
  3. Score each architecture with the metrics tech teams actually track:
       - Faithfulness, Answer Relevance, Context Relevance   (RAG triad, from the endpoint)
       - Answer Correctness vs ground truth                  (Gemini judge, reference-based)
       - Context Recall                                      (was the gold chunk retrieved?)
       - Retrieval IR: Recall@k, MRR                         (rank of the gold document)
  4. Aggregate per architecture and write RAG_BENCHMARK_REPORT.md + .json.

Stdlib-only (urllib) + pypdf. Run with the stack up:
    python scripts/rag_benchmark.py --n 12 --top-k 5
Env: GEMINI_API_KEY (read from process env or aare-x/.env), RETRIEVAL_URL (default localhost:8003).
"""
import os
import re
import sys
import json
import time
import math
import argparse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORPUS_DIR = Path(os.getenv("CORPUS_DIR_HOST", ROOT / "data" / "corpus"))
RETRIEVAL_URL = os.getenv("RETRIEVAL_URL", "http://localhost:8003")
GEMINI_MODEL = os.getenv("GEMINI_JUDGE_MODEL", "gemini-2.5-flash-lite")
TOKEN_RE = re.compile(r"[a-z0-9]{3,}")


# ---- env / gemini ----------------------------------------------------------
def load_gemini_key() -> str:
    key = os.getenv("GEMINI_API_KEY", "")
    if not key:
        envf = ROOT / ".env"
        if envf.exists():
            for line in envf.read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.startswith("GEMINI_API_KEY="):
                    key = line.split("=", 1)[1].strip()
                    break
    return key


GEMINI_KEY = load_gemini_key()


def gemini_json(system: str, user: str, max_tokens: int = 400):
    if not GEMINI_KEY:
        return None
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent?key={GEMINI_KEY}"
    payload = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"parts": [{"text": user}]}],
        "generationConfig": {"responseMimeType": "application/json", "maxOutputTokens": max_tokens},
    }
    try:
        req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=40) as r:
            data = json.loads(r.read().decode())
        return json.loads(data["candidates"][0]["content"]["parts"][0]["text"])
    except Exception as e:
        print(f"  ! gemini_json failed: {e}")
        return None


def post(url: str, payload: dict, timeout: int = 90):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


# ---- corpus -> chunks ------------------------------------------------------
def read_pdf(path: Path) -> str:
    from pypdf import PdfReader
    return "\n\n".join((p.extract_text() or "") for p in PdfReader(str(path)).pages)


def chunk_text(text: str, size: int = 1000, overlap: int = 150):
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= size:
        return [text] if text else []
    out, start = [], 0
    while start < len(text):
        out.append(text[start:start + size])
        start += size - overlap
    return out


def sample_chunks(n: int):
    """Deterministically sample n reasonably-sized chunks across corpus docs."""
    files = sorted([p for p in CORPUS_DIR.glob("*") if p.suffix.lower() in (".pdf", ".md", ".txt")])
    picked = []
    for f in files:
        try:
            text = read_pdf(f) if f.suffix.lower() == ".pdf" else f.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        chunks = [c for c in chunk_text(text) if len(c) > 400]
        if chunks:
            picked.append((f.stem, chunks[len(chunks) // 2]))  # a middle chunk = representative
    # round-robin already 1/doc; trim/extend to n
    return picked[:n] if len(picked) >= n else picked


# ---- golden set ------------------------------------------------------------
_GOLDEN_SYS = (
    "You create evaluation data for a retrieval system. Given a CONTEXT passage, write ONE specific, "
    "self-contained question that can be answered SOLELY from the passage, and its concise ground-truth answer. "
    'Return ONLY JSON: {"question": "...", "ground_truth": "..."}'
)


def build_golden(samples):
    golden = []
    for doc_stem, chunk in samples:
        qa = gemini_json(_GOLDEN_SYS, f"CONTEXT:\n{chunk[:2000]}")
        if isinstance(qa, dict) and qa.get("question") and qa.get("ground_truth"):
            golden.append({"doc": doc_stem, "context": chunk, "question": qa["question"],
                           "ground_truth": qa["ground_truth"]})
            print(f"  + golden Q for {doc_stem}: {qa['question'][:70]}")
        time.sleep(0.4)  # gentle pacing
    return golden


# ---- metrics ---------------------------------------------------------------
def toks(s: str):
    return set(TOKEN_RE.findall((s or "").lower()))


def jaccard(a: str, b: str) -> float:
    ta, tb = toks(a), toks(b)
    return len(ta & tb) / len(ta | tb) if (ta or tb) else 0.0


_CORRECT_SYS = (
    "You grade answer correctness. Given QUESTION, the GROUND_TRUTH answer, and a CANDIDATE answer, "
    "score how correct/complete the CANDIDATE is vs GROUND_TRUTH in [0,1]. "
    'Return ONLY JSON: {"correctness": <float>}'
)


def answer_correctness(q, gt, cand):
    if not cand.strip():
        return 0.0
    out = gemini_json(_CORRECT_SYS, f"QUESTION:\n{q}\n\nGROUND_TRUTH:\n{gt}\n\nCANDIDATE:\n{cand}", max_tokens=60)
    try:
        return max(0.0, min(1.0, float(out["correctness"])))
    except Exception:
        return None


def retrieval_metrics(gold_doc, gold_context, contexts, top_k):
    """Recall@k + MRR using the gold document; context_recall via best content overlap."""
    rank = None
    for i, c in enumerate(contexts[:top_k]):
        title = (c.get("title") or "") + " " + (c.get("source") or "")
        if gold_doc.lower() in title.lower() or jaccard(gold_context, c.get("content", "")) >= 0.25:
            rank = i + 1
            break
    recall_at_k = 1.0 if rank else 0.0
    mrr = (1.0 / rank) if rank else 0.0
    best_overlap = max([jaccard(gold_context, c.get("content", "")) for c in contexts] or [0.0])
    return {"recall_at_k": recall_at_k, "mrr": round(mrr, 3), "context_recall": round(best_overlap, 3)}


# ---- main ------------------------------------------------------------------
def mean(xs):
    xs = [x for x in xs if isinstance(x, (int, float))]
    return round(sum(xs) / len(xs), 4) if xs else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=12, help="number of golden questions")
    ap.add_argument("--top-k", type=int, default=5)
    ap.add_argument("--arms", default="conventional,hybrid_rerank,graph,pageindex")
    args = ap.parse_args()

    if not GEMINI_KEY:
        print("ERROR: GEMINI_API_KEY not found (env or aare-x/.env). It's required for golden-set + correctness.")
        sys.exit(1)

    print(f"[1/3] Building synthetic golden set from {CORPUS_DIR} (target {args.n}) ...")
    golden = build_golden(sample_chunks(args.n))
    if not golden:
        print("ERROR: could not build a golden set (no corpus text or Gemini failed).")
        sys.exit(1)
    print(f"      golden questions: {len(golden)}")

    arms = args.arms.split(",")
    per_arm = {a: {"faithfulness": [], "answer_relevance": [], "context_relevance": [],
                   "answer_correctness": [], "recall_at_k": [], "mrr": [], "context_recall": [],
                   "latency_ms": []} for a in arms}

    print(f"[2/3] Running {len(golden)} questions x {len(arms)} architectures via {RETRIEVAL_URL}/api/v1/rag/compare ...")
    for gi, g in enumerate(golden):
        try:
            resp = post(f"{RETRIEVAL_URL}/api/v1/rag/compare",
                        {"query_text": g["question"], "top_k": args.top_k, "arms": arms})
        except Exception as e:
            print(f"  ! compare failed for Q{gi}: {e}")
            continue
        for arm_res in resp.get("arms", []):
            a = arm_res["arm"]
            if a not in per_arm:
                continue
            m = arm_res.get("metrics") or {}
            per_arm[a]["faithfulness"].append(m.get("faithfulness"))
            per_arm[a]["answer_relevance"].append(m.get("answer_relevance"))
            per_arm[a]["context_relevance"].append(m.get("context_relevance"))
            per_arm[a]["latency_ms"].append(arm_res.get("total_latency_ms"))
            rm = retrieval_metrics(g["doc"], g["context"], arm_res.get("contexts", []), args.top_k)
            for k, v in rm.items():
                per_arm[a][k].append(v)
            per_arm[a]["answer_correctness"].append(
                answer_correctness(g["question"], g["ground_truth"], arm_res.get("answer", "")))
        print(f"  Q{gi + 1}/{len(golden)} done")

    print("[3/3] Aggregating + writing report ...")
    summary = {a: {k: mean(v) for k, v in mets.items()} for a, mets in per_arm.items()}

    def quality(a):
        s = summary[a]
        vals = [s.get(k) for k in ("faithfulness", "answer_relevance", "answer_correctness", "context_recall")]
        vals = [v for v in vals if isinstance(v, (int, float))]
        return sum(vals) / len(vals) if vals else -1
    winner = max(arms, key=quality)

    out = {"corpus_dir": str(CORPUS_DIR), "questions": len(golden), "top_k": args.top_k,
           "arms": arms, "summary": summary, "winner": winner}
    (ROOT / "RAG_BENCHMARK_REPORT.json").write_text(json.dumps(out, indent=2), encoding="utf-8")

    cols = ["faithfulness", "answer_relevance", "context_relevance", "answer_correctness",
            "context_recall", "recall_at_k", "mrr", "latency_ms"]
    lines = [f"# RAG Architecture Benchmark", "",
             f"Corpus: `{CORPUS_DIR}` · Questions: **{len(golden)}** (synthetic golden set) · top_k: {args.top_k}", "",
             "Metrics: RAG triad (faithfulness / answer-relevance / context-relevance, reference-free) + "
             "answer-correctness vs ground truth + retrieval IR (context-recall / Recall@k / MRR).", "",
             "| Architecture | " + " | ".join(cols) + " |",
             "|" + "---|" * (len(cols) + 1)]
    for a in arms:
        s = summary[a]
        row = " | ".join("" if s.get(c) is None else f"{s[c]:.3f}" if c != "latency_ms" else f"{s[c]:.0f}" for c in cols)
        lines.append(f"| {a} | {row} |")
    lines += ["", f"**Winner (avg of faithfulness, answer-relevance, correctness, context-recall): `{winner}`**", ""]
    (ROOT / "RAG_BENCHMARK_REPORT.md").write_text("\n".join(lines), encoding="utf-8")

    print(f"\nDONE. Winner: {winner}")
    print(f"Wrote RAG_BENCHMARK_REPORT.md and .json to {ROOT}")


if __name__ == "__main__":
    main()
