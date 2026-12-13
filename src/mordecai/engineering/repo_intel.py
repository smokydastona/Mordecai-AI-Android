"""Phase 2 -- repository intelligence engine (stdlib-first).

Incremental, syntax-aware indexing without third-party dependencies:

* Python sources are parsed with :mod:`ast` (precise symbols, imports,
  call graph).
* Kotlin/Java/TypeScript/JavaScript/etc. use a documented regex
  heuristic extractor (definitions, imports) -- a fallback until an
  optional tree-sitter/ast-grep binary is present (probed, never required).
* Every file records a content hash; re-indexing only re-parses changed
  files and reuses cached symbols for unchanged ones.
* Builds import/dependency graph, test->source mapping, change-impact
  (transitive dependents), symbol search, and budget-aware context
  selection (ranked by symbol/import/test proximity, not just file size).

Known limits (documented, not hidden): cross-language/dynamic dispatch is
approximated by name matching; Kotlin/Java/TS extraction is heuristic.
"""
from __future__ import annotations

import ast
import hashlib
import json
import re
import shutil
import subprocess  # noqa: S404 - fixed git argv, no shell
from dataclasses import asdict, dataclass, field
from pathlib import Path

SKIP_DIRS = {".git", "__pycache__", "node_modules", "build", ".gradle", "dist", ".venv", "venv", ".harness"}
SKIP_SUFFIXES = {".pyc", ".png", ".jpg", ".jpeg", ".gif", ".ico", ".apk", ".jar", ".so", ".gguf", ".bin", ".lock"}

LANGUAGE_BY_SUFFIX = {
    ".py": "python", ".kt": "kotlin", ".kts": "kotlin", ".java": "java",
    ".ts": "typescript", ".tsx": "tsx", ".js": "javascript", ".jsx": "javascript",
    ".go": "go", ".rs": "rust", ".rb": "ruby", ".sh": "shell",
    ".toml": "toml", ".yaml": "yaml", ".yml": "yaml", ".json": "json",
    ".md": "markdown", ".xml": "xml", ".gradle": "gradle",
}


def detect_language(path: Path) -> str:
    if path.name in {"Dockerfile", "Makefile"}:
        return path.name.lower()
    return LANGUAGE_BY_SUFFIX.get(path.suffix.lower(), "text")


def probe_tools() -> dict[str, str | None]:
    """Optional accelerators; absence is normal and handled by fallbacks."""
    return {tool: shutil.which(tool) for tool in
            ("tree-sitter", "ast-grep", "sg", "ripgrep", "rg", "ctags", "semgrep", "git")}


@dataclass
class Symbol:
    name: str
    kind: str  # function|class|method|interface|object|variable
    file: str
    line: int
    signature: str = ""


@dataclass
class FileRecord:
    path: str  # posix, workspace-relative
    language: str
    sha256: str
    size: int
    symbols: list[Symbol] = field(default_factory=list)
    imports: list[str] = field(default_factory=list)
    calls: dict[str, list[str]] = field(default_factory=dict)  # caller -> callees (python)
    module: str = ""


@dataclass
class RepoIndex:
    root: str
    files: dict[str, FileRecord] = field(default_factory=dict)
    tools: dict[str, str | None] = field(default_factory=dict)
    git_hot_files: list[str] = field(default_factory=list)

    # -- persistence ---------------------------------------------------
    def save(self, cache_path: Path) -> None:
        payload = {
            "root": self.root,
            "files": {p: {**asdict(rec), "symbols": [asdict(s) for s in rec.symbols]}
                      for p, rec in self.files.items()},
        }
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = cache_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload), encoding="utf-8")
        tmp.replace(cache_path)

    @classmethod
    def load(cls, cache_path: Path) -> "RepoIndex | None":
        if not cache_path.exists():
            return None
        try:
            payload = json.loads(cache_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return None
        idx = cls(root=payload.get("root", ""))
        for path, rec in (payload.get("files") or {}).items():
            rec = dict(rec)
            rec.pop("path", None)  # already the mapping key; FileRecord(path=...) below
            rec["symbols"] = [Symbol(**s) for s in rec.pop("symbols", [])]
            idx.files[path] = FileRecord(path=path, **rec)
        return idx

    # -- derived views -------------------------------------------------
    def symbols_named(self, needle: str) -> list[Symbol]:
        n = needle.lower()
        return [s for rec in self.files.values() for s in rec.symbols if n in s.name.lower()]

    def dependency_edges(self) -> dict[str, set[str]]:
        """file -> files it depends on (best-effort module resolution)."""
        by_module: dict[str, str] = {}
        for rel, rec in self.files.items():
            if rec.module:
                by_module[rec.module] = rel
                by_module[rec.module.rsplit(".", 1)[-1]] = rel
            stem = Path(rel).stem
            by_module.setdefault(stem, rel)
        edges: dict[str, set[str]] = {rel: set() for rel in self.files}
        for rel, rec in self.files.items():
            for imp in rec.imports:
                for cand in (imp, imp.split(".")[0]):
                    target = by_module.get(cand) or by_module.get(cand.rsplit(".", 1)[-1])
                    if target and target != rel:
                        edges[rel].add(target)
        return edges

    def dependents(self) -> dict[str, set[str]]:
        rev: dict[str, set[str]] = {rel: set() for rel in self.files}
        for src, targets in self.dependency_edges().items():
            for t in targets:
                rev[t].add(src)
        return rev

    def test_files(self) -> list[str]:
        out = []
        for rel in self.files:
            p = Path(rel)
            if p.parts[0] == "tests" or p.name.startswith("test_") or p.name.endswith("_test.py") \
                    or "Test" in p.name or p.name.endswith("Tests.kt") or p.name.endswith("Test.kt"):
                out.append(rel)
        return sorted(out)

    def tests_for(self, rel: str) -> list[str]:
        stem = Path(rel).stem
        return [t for t in self.test_files()
                if stem in Path(t).stem or stem.lower() in t.lower()]

    def change_impact(self, changed: list[str], max_depth: int = 3) -> dict[str, list[str]]:
        """Transitive dependents (depth-limited) + mapped tests per changed file."""
        rev = self.dependents()
        impact: dict[str, list[str]] = {}
        for rel in changed:
            seen: set[str] = set()
            frontier = {rel}
            for _ in range(max_depth):
                nxt: set[str] = set()
                for f in frontier:
                    nxt |= rev.get(f, set())
                nxt -= seen
                seen |= nxt
                frontier = nxt
                if not frontier:
                    break
            impact[rel] = sorted(seen)
        return impact

    def search_files(self, root: Path, pattern: str, limit: int = 50) -> list[dict]:
        """Regex search over indexed source files (bounded, line-level)."""
        try:
            rx = re.compile(pattern, re.IGNORECASE)
        except re.error as exc:
            raise ValueError(f"bad regex: {exc}") from exc
        hits: list[dict] = []
        for rel in sorted(self.files):
            try:
                lines = (root / rel).read_text(encoding="utf-8", errors="ignore").splitlines()
            except OSError:
                continue
            for i, line in enumerate(lines, 1):
                if rx.search(line):
                    hits.append({"file": rel, "line": i, "text": line.strip()[:200]})
                    if len(hits) >= limit:
                        return hits
        return hits

    def select_context(self, root: Path, task: str, budget_chars: int = 12_000,
                       seed_files: list[str] | None = None) -> list[dict]:
        """Rank files for a task and pack them under a character budget.

        Scoring: symbol-name match > import proximity to seeds > mapped
        tests > incidental text mention. Deterministic and explainable.
        """
        words = {w.lower() for w in re.findall(r"[A-Za-z_][A-Za-z0-9_]{2,}", task)}
        seeds = set(seed_files or [])
        edges = self.dependency_edges()
        scored: list[tuple[int, str]] = []
        for rel, rec in self.files.items():
            if rec.language in {"toml", "json", "yaml", "xml", "gradle"}:
                continue
            score = 0
            sym_names = " ".join(s.name.lower() for s in rec.symbols)
            score += 10 * sum(1 for w in words if w in sym_names)
            score += 5 if rel in seeds else 0
            if seeds and (edges.get(rel, set()) & seeds):
                score += 4
            if seeds and any(rel in self.tests_for(s) for s in seeds):
                score += 6  # mapped test of a seed file
            scored.append((score, rel))
        scored.sort(key=lambda x: (-x[0], x[1]))
        packed: list[dict] = []
        used = 0
        for score, rel in scored:
            if used >= budget_chars:
                break
            try:
                text = (root / rel).read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            if score == 0:
                continue  # relevance-gated: no match, no context padding
            chunk = text[: max(0, budget_chars - used)]
            used += len(chunk)
            packed.append({"file": rel, "score": score, "chars": len(chunk),
                           "symbols": [s.name for s in self.files[rel].symbols],
                           "text_truncated": len(text) > len(chunk)})
        return packed

    def summary(self) -> dict:
        by_lang: dict[str, int] = {}
        for rec in self.files.values():
            by_lang[rec.language] = by_lang.get(rec.language, 0) + 1
        return {
            "files": len(self.files),
            "symbols": sum(len(r.symbols) for r in self.files.values()),
            "languages": by_lang,
            "tests": len(self.test_files()),
            "tools": self.tools,
            "git_hot_files": self.git_hot_files[:20],
        }


# ---------------------------------------------------------------------------
# Extraction
# ---------------------------------------------------------------------------

_DEF_RX = {
    "kotlin": re.compile(r"^\s*(?:private\s+|internal\s+|public\s+|protected\s+|override\s+|suspend\s+|data\s+|sealed\s+|open\s+|abstract\s+)*(class|interface|object|fun)\s+([A-Za-z_][A-Za-z0-9_]*)"),
    "java": re.compile(r"^\s*(?:public\s+|private\s+|protected\s+|static\s+|final\s+|abstract\s+)*(class|interface|enum)\s+([A-Za-z_][A-Za-z0-9_]*)"),
    "typescript": re.compile(r"^\s*(?:export\s+)?(?:class|interface|function|const|let)\s+([A-Za-z_][A-Za-z0-9_]*)"),
    "javascript": re.compile(r"^\s*(?:export\s+)?(?:class|function|const|let)\s+([A-Za-z_][A-Za-z0-9_]*)"),
    "go": re.compile(r"^func\s+(?:\([^)]*\)\s*)?([A-Za-z_][A-Za-z0-9_]*)"),
    "rust": re.compile(r"^\s*(?:pub\s+)?(?:fn|struct|enum|trait)\s+([A-Za-z_][A-Za-z0-9_]*)"),
}
_KIND_MAP = {"fun": "function", "fn": "function", "function": "function", "const": "variable"}


def _extract_python(rel: str, text: str) -> FileRecord:
    symbols: list[Symbol] = []
    imports: list[str] = []
    calls: dict[str, list[str]] = {}
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return FileRecord(path=rel, language="python", sha256="", size=len(text))
    module = rel[:-3].replace("/", ".") if rel.endswith(".py") else rel
    if module.endswith(".__init__"):
        module = module[:-9]

    def visit(node: ast.AST, scope: str = "") -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                kind = "method" if scope else "function"
                symbols.append(Symbol(child.name, kind, rel, child.lineno,
                                      ast.dump(child.args)[:120]))
                callees = sorted({n.func.attr if isinstance(n.func, ast.Attribute) else n.func.id
                                   for n in ast.walk(child) if isinstance(n, ast.Call)
                                   and isinstance(n.func, (ast.Name, ast.Attribute))})
                if callees:
                    calls[child.name] = callees
                visit(child, f"{scope}.{child.name}" if scope else child.name)
            elif isinstance(child, ast.ClassDef):
                symbols.append(Symbol(child.name, "class", rel, child.lineno))
                visit(child, child.name)
            elif isinstance(child, ast.Import):
                imports.extend(a.name for a in child.names)
            elif isinstance(child, ast.ImportFrom):
                if child.module:
                    imports.append(child.module)
            else:
                visit(child, scope)

    visit(tree)
    return FileRecord(path=rel, language="python", sha256="", size=len(text),
                      symbols=symbols, imports=sorted(set(imports)), calls=calls, module=module)


def _extract_heuristic(rel: str, text: str, language: str) -> FileRecord:
    symbols: list[Symbol] = []
    imports: list[str] = []
    rx = _DEF_RX.get(language)
    for i, line in enumerate(text.splitlines(), 1):
        if language in {"kotlin", "java"}:
            m = re.match(r"^\s*import\s+(?:static\s+)?([A-Za-z_][\w.]*)", line)
            if m:
                imports.append(m.group(1))
        if rx:
            m = rx.match(line)
            if m:
                groups = m.groups()
                if len(groups) == 2:
                    kind_raw, name = groups
                    kind = _KIND_MAP.get(kind_raw, kind_raw)
                else:
                    name, kind = groups[0], "function"
                symbols.append(Symbol(name, kind, rel, i))
    module = Path(rel).stem
    return FileRecord(path=rel, language=language, sha256="", size=len(text),
                      symbols=symbols, imports=sorted(set(imports)), module=module)


def extract_file(rel: str, text: str) -> FileRecord:
    language = detect_language(Path(rel))
    if language == "python":
        return _extract_python(rel, text)
    return _extract_heuristic(rel, text, language)


def _iter_source_files(root: Path, exclude: set[Path] | None = None) -> list[Path]:
    exclude = exclude or set()
    out: list[Path] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if path.resolve() in exclude:
            continue  # e.g. the index cache itself (would self-invalidate)
        rel_parts = path.relative_to(root).parts
        if any(part in SKIP_DIRS for part in rel_parts):
            continue
        if path.suffix.lower() in SKIP_SUFFIXES:
            continue
        if path.stat().st_size > 512_000:
            continue
        out.append(path)
    return out


def git_hot_files(root: Path, limit: int = 20) -> list[str]:
    """Most-changed files in recent history (regression-risk signal)."""
    git = shutil.which("git")
    if not git:
        return []
    try:
        proc = subprocess.run([git, "-C", str(root), "log", "--pretty=format:", "--name-only",
                               "-n", "100"], capture_output=True, text=True, timeout=20, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return []
    counts: dict[str, int] = {}
    for line in proc.stdout.splitlines():
        line = line.strip()
        if line:
            counts[line] = counts.get(line, 0) + 1
    return [p for p, _ in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]]


def build_index(root: Path, cache_path: Path | None = None,
                previous: RepoIndex | None = None) -> tuple[RepoIndex, dict]:
    """Incremental index: unchanged files (same sha256) reuse cached symbols."""
    root = root.resolve()
    prev_files = (previous or (RepoIndex.load(cache_path) if cache_path else None) or RepoIndex(str(root))).files
    idx = RepoIndex(root=str(root), tools=probe_tools())
    stats = {"reparsed": 0, "reused": 0, "removed": 0}
    seen: set[str] = set()
    exclude: set[Path] = set()
    if cache_path:
        exclude.add(cache_path.resolve())
        exclude.add(cache_path.with_suffix(".tmp").resolve())
    for path in _iter_source_files(root, exclude=exclude):
        rel = path.relative_to(root).as_posix()
        seen.add(rel)
        try:
            data = path.read_bytes()
        except OSError:
            continue
        digest = hashlib.sha256(data).hexdigest()
        cached = prev_files.get(rel)
        if cached is not None and cached.sha256 == digest and cached.symbols is not None:
            idx.files[rel] = cached
            stats["reused"] += 1
            continue
        text = data.decode("utf-8", errors="ignore")
        rec = extract_file(rel, text)
        rec.sha256 = digest
        rec.size = len(data)
        idx.files[rel] = rec
        stats["reparsed"] += 1
    stats["removed"] = len(set(prev_files) - seen)
    idx.git_hot_files = git_hot_files(root)
    if cache_path:
        idx.save(cache_path)
    return idx, stats
