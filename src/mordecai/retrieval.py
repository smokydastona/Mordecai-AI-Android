from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from typing import Iterable, Mapping


@dataclass(frozen=True)
class RetrievalDocument:
    document_id: str
    text: str
    scope: tuple[str, ...] = ()
    category: str = ""
    applicability: Mapping[str, str] = field(default_factory=dict)
    revision: str = ""
    digest: str = ""
    source: str = ""
    revoked: bool = False
    superseded: bool = False
    verified_operational_source: bool = False

    def effective_digest(self) -> str:
        if self.digest:
            return self.digest
        return hashlib.sha256(self.text.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class RetrievalHit:
    document_id: str
    source: str
    revision: str
    digest: str
    score: float
    matched_terms: tuple[str, ...]
    evidence: str


@dataclass(frozen=True)
class RetrievalResponse:
    hits: tuple[RetrievalHit, ...]
    abstained: bool
    reason: str
    corpus_generation: str


def _tokens(text: str) -> set[str]:
    return {token for token in re.findall(r"[a-z0-9]+", text.lower()) if len(token) > 1}


def retrieve(
    query: str,
    documents: Iterable[RetrievalDocument],
    *,
    scope: tuple[str, ...] = (),
    category: str | None = None,
    applicability: Mapping[str, str] | None = None,
    limit: int = 5,
) -> RetrievalResponse:
    query_tokens = _tokens(query)
    corpus_digest = hashlib.sha256()
    eligible: list[tuple[RetrievalDocument, float, tuple[str, ...], str]] = []
    required_applicability = dict(applicability or {})

    for document in sorted(documents, key=lambda item: item.document_id):
        corpus_digest.update(document.document_id.encode("utf-8"))
        corpus_digest.update(b"\0")
        corpus_digest.update(document.effective_digest().encode("ascii"))
        corpus_digest.update(b"\0")
        if document.revoked or document.superseded:
            continue
        if scope and document.scope and not set(scope).intersection(document.scope):
            continue
        if category and document.category and document.category != category:
            continue
        if any(document.applicability.get(key) not in {"*", str(value)} for key, value in required_applicability.items()):
            continue

        document_tokens = _tokens(" ".join((document.text, document.source, document.category)))
        matched = tuple(sorted(query_tokens & document_tokens))
        if not matched:
            continue
        coverage = len(matched) / max(len(query_tokens), 1)
        score = round((len(matched) * 1.5 + coverage) / 2.5, 6)
        evidence = " ".join(document.text.split())[:500]
        eligible.append((document, score, matched, evidence))

    if not eligible:
        return RetrievalResponse(
            hits=(),
            abstained=True,
            reason="no_positive_evidence",
            corpus_generation=corpus_digest.hexdigest(),
        )

    eligible.sort(key=lambda item: (-item[1], item[0].document_id))
    hits = tuple(
        RetrievalHit(
            document_id=document.document_id,
            source=document.source,
            revision=document.revision,
            digest=document.effective_digest(),
            score=score,
            matched_terms=matched,
            evidence=evidence,
        )
        for document, score, matched, evidence in eligible[:max(0, limit)]
    )
    return RetrievalResponse(
        hits=hits,
        abstained=False,
        reason="positive_evidence",
        corpus_generation=corpus_digest.hexdigest(),
    )
