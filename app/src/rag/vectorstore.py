"""Hybrid search over the AgriPulse knowledge base (app/data/kb/*.md).

Used for the `explain` intent (how forecasts work, what each page does, how to
subscribe...). Numeric questions never touch this module -- lookup.py answers
those from the dataframes.

Every KB file has an "## English" and a "## Kiswahili" section; each section is
one chunk, so a Swahili question can match the Swahili text. Retrieval fuses a
vector search (ChromaDB + MiniLM) with BM25 keyword search by Reciprocal Rank
Fusion. MiniLM is English-centric and truncates long chunks, so BM25 is what
carries Swahili questions and exact names (page names, market names).
"""

from __future__ import annotations

import hashlib
import math
import re
from collections import Counter
from pathlib import Path

KB_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "kb"
CHROMA_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "chroma"
COLLECTION_NAME = "agripulse_kb"
EMBEDDING_MODEL = "all-MiniLM-L6-v2"
RRF_K = 60
# No-result guard: a question is answerable from the KB if its meaning is close
# (cosine >= STRONG_COSINE), or it shares real keywords AND is at least loosely
# related in meaning (BM25 >= MIN_BM25 and cosine >= MIN_COSINE). Keyword overlap
# alone is not enough: "who won the world cup" shares words with the policy doc.
# Otherwise query() returns [] and the caller must not call the LLM.
# Tuned on app/tests/rag_eval.py.
STRONG_COSINE = 0.33
MIN_BM25 = 4.5
MIN_COSINE = 0.15

_TOKEN_RE = re.compile(r"[a-zA-Z0-9]+")
_STOP = set("""a an and are as at be by can do does for from has have how i if in is it its me my of on or
the this to was what when where which who why will with you your about there their them than then
na ya wa la za kwa ni je cha vya kwenye katika au hii hiyo huu ile kama pia sana tu""".split())

_client = None
_collection = None
_chunks: list[dict] | None = None
_bm25 = None


def _tokens(text: str) -> list[str]:
    return [t for t in _TOKEN_RE.findall(text.lower()) if t not in _STOP]


def load_chunks() -> list[dict]:
    """One chunk per language section of every KB file (whole file if it has no sections)."""
    global _chunks
    if _chunks is None:
        _chunks = []
        for path in sorted(KB_DIR.glob("*.md")):
            text = path.read_text(encoding="utf-8")
            title = text.splitlines()[0].lstrip("# ").strip() if text else path.stem
            sections = re.split(r"^## (English|Kiswahili)\s*$", text, flags=re.M)
            parts = ([("en", sections[i + 1]) if sections[i] == "English" else ("sw", sections[i + 1])
                      for i in range(1, len(sections) - 1, 2)] or [("en", text)])
            for lang, body in parts:
                _chunks.append({"id": f"{path.stem}#{lang}", "source": path.name, "title": title,
                                "lang": lang, "text": f"{title}\n{body.strip()}"})
    return _chunks


def _pieces() -> list[tuple[str, str]]:
    """(section id, text) pieces of <= ~90 words for the vector index. MiniLM reads only
    the first 256 tokens, so a whole section would hide its later lines; a hit on any piece
    counts for its section ("small-to-big")."""
    out = []
    for c in load_chunks():
        title, _, body = c["text"].partition("\n")
        buf: list[str] = []
        for line in [ln for ln in body.splitlines() if ln.strip()] + [None]:
            if line is None or (buf and len(" ".join(buf + [line]).split()) > 90):
                if buf:
                    out.append((c["id"], title + "\n" + "\n".join(buf)))
                buf = []
            if line is not None:
                buf.append(line)
    return out


class _BM25:
    def __init__(self, docs: list[list[str]], k1: float = 1.5, b: float = 0.75):
        self.docs, self.k1, self.b = [Counter(d) for d in docs], k1, b
        self.lens = [len(d) for d in docs]
        self.avg = sum(self.lens) / max(len(docs), 1)
        df = Counter(t for d in docs for t in set(d))
        n = len(docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def scores(self, query: list[str]) -> list[float]:
        out = []
        for tf, length in zip(self.docs, self.lens):
            s = 0.0
            for t in query:
                if t in tf:
                    f = tf[t]
                    s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * length / self.avg))
            out.append(s)
        return out


def _kb_hash() -> str:
    # "v2:" = paragraph-piece index; bump it when the indexing scheme changes
    return hashlib.sha1(("v2:" + "".join(c["id"] + c["text"] for c in load_chunks())).encode()).hexdigest()[:16]


def get_collection():
    """Chroma collection, rebuilt whenever the KB text changes (hash stored in its metadata)."""
    global _client, _collection
    if _collection is None:
        import chromadb
        from chromadb.utils import embedding_functions

        CHROMA_DIR.mkdir(parents=True, exist_ok=True)
        _client = _client or chromadb.PersistentClient(path=str(CHROMA_DIR))
        ef = embedding_functions.SentenceTransformerEmbeddingFunction(model_name=EMBEDDING_MODEL)
        want = _kb_hash()
        try:
            col = _client.get_collection(COLLECTION_NAME, embedding_function=ef)
            if (col.metadata or {}).get("kb_hash") != want:
                _client.delete_collection(COLLECTION_NAME)
                col = None
        except Exception:
            col = None
        if col is None:
            col = _client.create_collection(COLLECTION_NAME, embedding_function=ef,
                                            metadata={"kb_hash": want, "hnsw:space": "cosine"})
            pieces = _pieces()
            col.add(ids=[f"{sid}~{i}" for i, (sid, _) in enumerate(pieces)], documents=[t for _, t in pieces],
                    metadatas=[{"section": sid} for sid, _ in pieces])
        _collection = col
    return _collection


def build_index(force: bool = False) -> int:
    """Kept for scripts that pre-build the index. Returns the number of chunks."""
    global _collection
    if force and _client is not None:
        try:
            _client.delete_collection(COLLECTION_NAME)
        except Exception:
            pass
        _collection = None
    get_collection()
    return len(load_chunks())


def _vector_ranks(question: str, n: int) -> dict[str, tuple[int, float]]:
    """chunk id -> (rank, cosine similarity). Empty if the vector store is unavailable."""
    try:
        res = get_collection().query(query_texts=[question], n_results=n)
    except Exception as e:  # hybrid degrades to keyword-only, but say so
        print(f"[rag] vector search failed, keyword only: {type(e).__name__} {e}")
        return {}
    out: dict[str, tuple[int, float]] = {}
    for meta, dist in zip(res["metadatas"][0], res["distances"][0]):  # best piece per section, in rank order
        if meta["section"] not in out:
            out[meta["section"]] = (len(out), 1 - dist)
    return out


def query(question: str, n_results: int = 3, language: str | None = None) -> list[dict]:
    """Top-n KB chunks by RRF of vector + BM25 ranks; [] when nothing is relevant (no-result guard).

    Each hit has source, title, lang, text, and the scores that got it there.
    With `language`, a chunk in that language is preferred over its other-language twin.
    """
    global _bm25
    chunks = load_chunks()
    if _bm25 is None:
        _bm25 = _BM25([_tokens(c["text"]) for c in chunks])
    bm = _bm25.scores(_tokens(question))
    bm_order = sorted(range(len(chunks)), key=lambda i: -bm[i])
    vec = _vector_ranks(question, n=30)

    best_bm = max(bm, default=0.0)
    if language == "sw":
        # MiniLM is English-only: on Kiswahili its similarities are noise ("Habari yako" scored 0.36
        # against an unrelated doc), so Kiswahili ranks and guards on keywords alone.
        # ponytail: swap to a multilingual embedder (e.g. multilingual-e5-small) to restore hybrid for sw.
        vec = {}
        if best_bm < MIN_BM25:
            return []
    else:
        best_cos = max((cos for _, cos in vec.values()), default=0.0)
        if not (best_cos >= STRONG_COSINE or (best_bm >= MIN_BM25 and best_cos >= MIN_COSINE)):
            return []

    fused: dict[int, float] = {}
    for rank, i in enumerate(bm_order[:10]):
        if bm[i] > 0:
            fused[i] = fused.get(i, 0) + 1 / (RRF_K + rank)
    index = {c["id"]: i for i, c in enumerate(chunks)}
    for cid, (rank, _) in vec.items():
        if cid in index:
            fused[index[cid]] = fused.get(index[cid], 0) + 1 / (RRF_K + rank)

    hits, seen = [], set()
    for i in sorted(fused, key=lambda i: -fused[i]):
        c = chunks[i]
        if c["source"] in seen:  # one chunk per file: its twin is the same content in the other language
            continue
        if language and c["lang"] != language:
            twin = index.get(f"{Path(c['source']).stem}#{language}")
            c = chunks[twin] if twin is not None else c
        seen.add(c["source"])
        hits.append({**c, "rrf": fused[i], "bm25": bm[i], "cosine": vec.get(chunks[i]["id"], (0, 0.0))[1]})
        if len(hits) == n_results:
            break
    return hits
