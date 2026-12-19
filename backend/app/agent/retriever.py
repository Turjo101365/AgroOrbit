"""LangChain guide search: load, split, embed (NVIDIA when a key is set), retrieve with sources.

Without a key, a word-match search runs instead, so the agent still works offline.
"""
import math
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever

from app.config import get_settings

WORD = re.compile(r"[a-z0-9]+|[ঀ-৿]+")
STOP = set("the a an of and or to in on for is are be it this that with by as at from can how what which why do does my our".split())


def tokens(text: str) -> list[str]:
    return [w for w in WORD.findall(text.lower()) if w not in STOP and len(w) > 1]


def load_guides(folder: Path) -> list[Document]:
    docs = []
    for f in sorted(folder.glob("*.md")):
        raw = f.read_text(encoding="utf-8")
        meta, body = {}, raw
        if raw.startswith("---"):
            head, body = raw[3:].split("---", 1)
            meta = dict(line.split(":", 1) for line in head.strip().splitlines() if ":" in line)
            meta = {k.strip(): v.strip() for k, v in meta.items()}
        docs.append(Document(page_content=body.strip(), metadata={"source_name": meta.get("title", f.stem),
                                                                  "source_url": meta.get("url", ""),
                                                                  "language": meta.get("language", "en"), "file": f.name}))
    return docs


def split(docs: list[Document], size: int = 600) -> list[Document]:
    """Paragraph chunks; each keeps its source. Long paragraphs are cut at sentence ends."""
    out = []
    for d in docs:
        for para in re.split(r"\n\s*\n", d.page_content):
            buf = ""
            for sent in re.split(r"(?<=[.।!?])\s+", para.strip()):
                if buf and len(buf) + len(sent) > size:
                    out.append(Document(page_content=buf.strip(), metadata=dict(d.metadata)))
                    buf = ""
                buf += sent + " "
            if buf.strip():
                out.append(Document(page_content=buf.strip(), metadata=dict(d.metadata)))
    return out


class GuideRetriever(BaseRetriever):
    """Top-k chunks for a question. Uses embeddings when given, otherwise BM25-style word match."""
    chunks: list[Document]
    k: int = 3
    vectors: list[list[float]] | None = None
    embedder: object | None = None

    def _get_relevant_documents(self, query: str, *, run_manager: CallbackManagerForRetrieverRun) -> list[Document]:
        if self.vectors is not None and self.embedder is not None:
            try:
                q = self.embedder.embed_query(query)
                scored = [(cos(q, v), d) for v, d in zip(self.vectors, self.chunks)]
                return self._top(scored, 0.2)
            except Exception:  # network or key problem: fall back to word match
                pass
        return self._top(self._bm25(query), 0.01)

    def _top(self, scored, floor):
        scored = sorted(scored, key=lambda x: -x[0])[: self.k]
        out = []
        for s, d in scored:
            if s > floor:
                out.append(Document(page_content=d.page_content, metadata={**d.metadata, "score": round(float(s), 3)}))
        return out

    def _bm25(self, query: str, k1: float = 1.4, b: float = 0.75):
        docs = [tokens(d.page_content) for d in self.chunks]
        n = len(docs)
        avg = sum(map(len, docs)) / max(1, n)
        df = Counter(w for d in docs for w in set(d))
        q = tokens(query)
        scored = []
        for toks, d in zip(docs, self.chunks):
            tf = Counter(toks)
            s = 0.0
            for w in q:
                if w in tf:
                    idf = math.log(1 + (n - df[w] + 0.5) / (df[w] + 0.5))
                    s += idf * tf[w] * (k1 + 1) / (tf[w] + k1 * (1 - b + b * len(toks) / avg))
            scored.append((s, d))
        return scored


def cos(a: list[float], b: list[float]) -> float:
    na = math.sqrt(sum(x * x for x in a)) or 1
    nb = math.sqrt(sum(x * x for x in b)) or 1
    return sum(x * y for x, y in zip(a, b)) / (na * nb)


def make_embedder():
    s = get_settings()
    if not s.has_llm or not s.nvidia_embed_model:
        return None
    try:
        from langchain_nvidia_ai_endpoints import NVIDIAEmbeddings
        return NVIDIAEmbeddings(model=s.nvidia_embed_model, api_key=s.nvidia_api_key, truncate="END")
    except Exception:
        return None


@lru_cache
def get_retriever() -> GuideRetriever:
    chunks = split(load_guides(get_settings().guide_dir))
    embedder = make_embedder()
    vectors = None
    if embedder is not None:
        try:
            vectors = embedder.embed_documents([c.page_content for c in chunks])
        except Exception:
            embedder = None
    return GuideRetriever(chunks=chunks, vectors=vectors, embedder=embedder)


def store_chunks(db) -> int:
    """Copies the current chunks into guide_chunks so the database shows what the agent can cite."""
    from sqlalchemy import delete

    from app.db.models import GuideChunk
    r = get_retriever()
    db.execute(delete(GuideChunk))
    for i, c in enumerate(r.chunks):
        db.add(GuideChunk(source_name=c.metadata["source_name"], source_url=c.metadata["source_url"],
                          language=c.metadata["language"], text=c.page_content,
                          embedding=r.vectors[i] if r.vectors else None))
    db.commit()
    return len(r.chunks)
