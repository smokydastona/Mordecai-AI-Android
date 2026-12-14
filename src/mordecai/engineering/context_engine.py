@file-block
"""
ContextEngine – context selection and budgeting for repository‑scale
source retrieval (Part F2).

Implements:
* Relevant‑symbol selection based on user request
* Import / call relationship traversal
* Test‑to‑source mapping
* Recent modifications priority
* Token‑budget aware context window
* Iterative retrieval (multi‑pass) rather than blind context inflation
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from mordecai.engineering.repo_intel import RepoIndex


@dataclass
class ContextItem:
    """A single piece of context (file, symbol, or snippet)."""
    file_path: Path
    symbol: Optional[str] = None  # function/class name if available
    snippet: str = ""
    relevance_score: float = 0.0
    token_estimate: int = 0


@dataclass
class ContextBudget:
    """Token budget and allocation rules."""
    max_total_tokens: int = 8000
    max_per_file_tokens: int = 2000
    max_files: int = 20
    min_relevance_threshold: float = 0.3


class ContextEngine:
    """Select and budget context from a repository index."""

    def __init__(
        self,
        repo_index: RepoIndex,
        budget: Optional[ContextBudget] = None,
    ) -> None:
        self.repo_index = repo_index
        self.budget = budget or ContextBudget()

    def select_context(
        self,
        query: str,
        *,
        changed_files: Optional[List[Path]] = None,
        test_files: Optional[List[Path]] = None,
    ) -> List[ContextItem]:
        """
        Iterative retrieval:
        1. Direct symbol matches from query
        2. Imports / call graph expansion
        3. Test → source mapping
        4. Recently modified files
        5. Budget enforcement and trimming
        """
        candidates: List[ContextItem] = []

        # 1. Direct symbol matches (heuristic: search index for query tokens)
        query_tokens = set(query.lower().split())
        for file_path, symbols in self.repo_index.symbols.items():
            for sym in symbols:
                if any(tok in sym.lower() for tok in query_tokens):
                    candidates.append(ContextItem(
                        file_path=file_path,
                        symbol=sym,
                        snippet=self._extract_snippet(file_path, sym),
                        relevance_score=1.0,
                    ))

        # 2. Import / call graph neighbours (one hop)
        expanded = set()
        for c in candidates:
            for neighbour in self._neighbours(c.file_path, c.symbol):
                if neighbour not in expanded:
                    expanded.add(neighbour)
                    candidates.append(ContextItem(
                        file_path=neighbour,
                        symbol=None,
                        snippet=self._extract_snippet(neighbour),
                        relevance_score=0.7,
                    ))

        # 3. Test → source mapping
        if test_files:
            for tf in test_files:
                src = self.repo_index.test_to_source.get(tf)
                if src:
                    candidates.append(ContextItem(
                        file_path=src,
                        symbol=None,
                        snippet=self._extract_snippet(src),
                        relevance_score=0.8,
                    ))

        # 4. Recently modified files
        if changed_files:
            for cf in changed_files[:5]:  # top 5
                candidates.append(ContextItem(
                    file_path=cf,
                    symbol=None,
                    snippet=self._extract_snippet(cf),
                    relevance_score=0.6,
                ))

        # 5. Deduplicate by file path (keep highest relevance)
        dedup: Dict[Path, ContextItem] = {}
        for c in candidates:
            if c.file_path not in dedup or c.relevance_score > dedup[c.file_path].relevance_score:
                dedup[c.file_path] = c
        candidates = list(dedup.values())

        # 6. Sort by relevance, trim by budget
        candidates.sort(key=lambda x: x.relevance_score, reverse=True)
        return self._apply_budget(candidates)

    def _neighbours(self, file_path: Path, symbol: Optional[str]) -> Set[Path]:
        """Return one‑hop import/call neighbours from the index."""
        neighbours = set()
        # Import graph
        for imp in self.repo_index.imports.get(file_path, []):
            neighbours.add(imp)
        # Call graph (caller/callee)
        for caller, callees in self.repo_index.call_graph.items():
            if file_path in callees or (symbol and any(sym in caller for sym in [symbol])):
                neighbours.add(caller)
        for callee, callers in self.repo_index.reverse_call_graph.items():
            if file_path in callers:
                neighbours.add(callee)
        return neighbours

    def _extract_snippet(self, file_path: Path, symbol: Optional[str] = None) -> str:
        """Return a bounded snippet around the symbol or file start."""
        try:
            text = file_path.read_text(encoding="utf-8", errors="replace")
            if symbol:
                # Find the line containing the symbol
                lines = text.splitlines()
                for i, line in enumerate(lines):
                    if symbol in line:
                        start = max(0, i - 5)
                        end = min(len(lines), i + 15)
                        return "\n".join(lines[start:end])
            # Fallback: first 50 lines
            return "\n".join(text.splitlines()[:50])
        except Exception:
            return ""

    def _apply_budget(self, items: List[ContextItem]) -> List[ContextItem]:
        """Trim items to fit within token budget."""
        total_tokens = 0
        selected: List[ContextItem] = []
        for item in items:
            # Rough token estimate: 1 token ~ 4 chars
            item.token_estimate = max(1, len(item.snippet) // 4)
            if total_tokens + item.token_estimate > self.budget.max_total_tokens:
                break
            if item.token_estimate > self.budget.max_per_file_tokens:
                # Truncate snippet
                max_chars = self.budget.max_per_file_tokens * 4
                item.snippet = item.snippet[:max_chars]
                item.token_estimate = self.budget.max_per_file_tokens
            if len(selected) >= self.budget.max_files:
                break
            selected.append(item)
            total_tokens += item.token_estimate
        return selected


if __name__ == "__main__":
    # Simple self‑test
    from mordecai.engineering.repo_intel import RepoIndex
    idx = RepoIndex()
    engine = ContextEngine(idx)
    ctx = engine.select_context("def hello")
    for c in ctx:
        print(c.file_path, c.relevance_score, c.token_estimate)
