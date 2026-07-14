"""Semantic-ish similarity for Q&A dedup (F5).

MVP: dependency-free TF-IDF cosine over French/English text. Good enough
for course-sized question banks (hundreds of items) and works offline.

Upgrade path (documented, seam preserved): replace `rank()` with a
pgvector cosine query over stored embeddings (Voyage/OpenAI) — the caller
contract (query, candidates) -> [(index, score)] stays identical.
"""
import math
import re
import unicodedata
from collections import Counter

_STOP = set("""le la les un une des de du au aux et ou mais donc or ni car a à est sont
suis es être avoir j'ai je tu il elle on nous vous ils elles ce cette ces mon ma mes
ton ta tes son sa ses que qui quoi dont où ne pas plus moins très dans sur sous pour
par avec sans chez the a an and or but of to in on for is are was were be been do
does did what how why when where which this that these those i you he she it we they
my your can could should would""".split())


def _normalize(text: str) -> list[str]:
    text = unicodedata.normalize("NFD", text.lower())
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")  # strip accents

    # --- Québécois interrogative particle "-tu" -----------------------
    # In fr-CA, a postverbal "-tu" turns a statement into a yes/no question:
    #   « Tu viens-tu ? » = « Est-ce que tu viens ? »
    # It is NOT the pronoun "tu". If we let the generic tokenizer split on the
    # hyphen, "viens-tu" becomes "viens" + "tu", and "tu" is a stopword — so the
    # question-ness disappears and "Tu viens-tu?" collapses onto "Tu viens.".
    # We protect it by rewriting a hyphenated "-tu" into a standalone marker
    # token BEFORE tokenizing, so the interrogative signal survives.
    text = re.sub(r"(\w)-tu\b", r"\1 qtu_particle", text)

    tokens = re.findall(r"[a-z0-9_]+", text)
    tokens = [t[:-1] if len(t) > 3 and t.endswith("s") and t != "qtu_particle"
              else t for t in tokens]  # light plural stem (skip our marker)
    # Keep the marker even though it's short / would otherwise be filtered.
    return [t for t in tokens
            if t == "qtu_particle" or (t not in _STOP and len(t) > 1)]


def rank(query: str, candidates: list[str]) -> list[tuple[int, float]]:
    """Return (candidate_index, cosine_score) sorted best-first."""
    docs = [_normalize(c) for c in candidates]
    q = _normalize(query)
    if not q or not docs:
        return []

    n = len(docs)
    df: Counter = Counter()
    for d in docs:
        df.update(set(d))

    def vec(tokens: list[str]) -> dict[str, float]:
        tf = Counter(tokens)
        return {t: (c / len(tokens)) * math.log((1 + n) / (1 + df.get(t, 0)) ) + 1e-9
                for t, c in tf.items()}

    def cosine(a: dict, b: dict) -> float:
        common = set(a) & set(b)
        num = sum(a[t] * b[t] for t in common)
        den = math.sqrt(sum(v * v for v in a.values())) * math.sqrt(sum(v * v for v in b.values()))
        return num / den if den else 0.0

    qv = vec(q)
    scored = [(i, cosine(qv, vec(d))) for i, d in enumerate(docs)]
    return sorted(scored, key=lambda x: x[1], reverse=True)
