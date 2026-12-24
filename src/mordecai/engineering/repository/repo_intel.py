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
import os
import re
import shutil
import subprocess  # noqa: S404 - fixed git argv, no shell
from dataclasses import asdict, dataclass, field
from pathlib import Path

SKIP_DIRS = {".git", "__pycache__", "node_modules", "build", ".gradle", "dist", ".venv", "venv", ".harness"}
SKIP_SUFFIXES = {".pyc", ".png", ".jpg", ".jpeg", ".gif", ".ico", ".apk", ".jar", ".so", ".gguf", ".bin", ".lock"}
MAX_INDEXED_FILE_BYTES = 512_000

LANGUAGE_BY_SUFFIX = {
    ".py": "python", ".kt": "kotlin", ".kts": "kotlin", ".java": "java",
    ".ts": "typescript", ".tsx": "tsx", ".mts": "typescript", ".cts": "typescript",
    ".js": "javascript", ".jsx": "javascript", ".mjs": "javascript", ".cjs": "javascript",
    ".go": "go", ".rs": "rust", ".rb": "ruby", ".sh": "shell", ".bash": "shell",
    ".c": "c", ".h": "c", ".cc": "cpp", ".cpp": "cpp", ".cxx": "cpp", ".c++": "cpp",
    ".hpp": "cpp", ".hh": "cpp", ".cs": "csharp", ".swift": "swift",
    ".sql": "sql", ".css": "css", ".html": "html", ".htm": "html",
    ".toml": "toml", ".yaml": "yaml", ".yml": "yaml", ".json": "json",
    ".md": "markdown", ".xml": "xml", ".gradle": "gradle",
}

# Languages with a definition/import heuristic extractor (see extract_file).
# Anything not listed here still indexes (hash/size/language) with no symbols.
EXTRACTOR_LANGUAGES = {
    "python", "kotlin", "java", "typescript", "tsx", "javascript", "go",
    "rust", "ruby", "shell", "c", "cpp", "csharp", "swift", "sql",
}


def detect_language(path: Path) -> str:
    if path.name in {"Dockerfile", "Makefile"}:
        return path.name.lower()
    return LANGUAGE_BY_SUFFIX.get(path.suffix.lower(), "text")


def _read_indexed_file(root: Path, rel: str | Path, *, errors: str = "ignore") -> str:
    workspace = root.resolve()
    target = (workspace / rel).resolve()
    if not target.is_relative_to(workspace):
        raise PermissionError(f"indexed path escapes workspace: {rel!r}")
    with target.open("rb") as stream:
        data = stream.read(MAX_INDEXED_FILE_BYTES + 1)
    if len(data) > MAX_INDEXED_FILE_BYTES:
        raise OSError(f"indexed file exceeds {MAX_INDEXED_FILE_BYTES} bytes: {rel!r}")
    return data.decode("utf-8", errors=errors).replace("\r\n", "\n").replace("\r", "\n")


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
            "tools": self.tools,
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
        if not isinstance(payload, dict):
            return None
        idx = cls(root=str(payload.get("root") or ""),
                  tools=dict(payload.get("tools") or {}))
        for path, rec in (payload.get("files") or {}).items():
            # A truncated/partially-written cache (power loss mid-save on an
            # older phone) must degrade to a re-index, never crash the caller.
            try:
                if not isinstance(rec, dict):
                    continue
                rec = dict(rec)
                rec.pop("path", None)  # already the mapping key; FileRecord(path=...) below
                symbols = []
                for s in rec.pop("symbols", []) or []:
                    if isinstance(s, dict) and "name" in s and "kind" in s and "line" in s:
                        symbols.append(Symbol(name=str(s["name"]), kind=str(s["kind"]),
                                              file=str(s.get("file") or path),
                                              line=int(s["line"]),
                                              signature=str(s.get("signature") or "")))
                rec["symbols"] = symbols
                rec.setdefault("sha256", "")
                rec.setdefault("size", 0)
                rec.setdefault("language", detect_language(Path(path)))
                rec.setdefault("imports", [])
                rec.setdefault("calls", {})
                rec.setdefault("module", "")
                idx.files[path] = FileRecord(path=path, **rec)
            except (TypeError, ValueError):
                continue  # skip the corrupt record; build_index will re-parse it
        return idx

    # -- derived views -------------------------------------------------
    def symbols_named(self, needle: str) -> list[Symbol]:
        n = needle.lower()
        return [s for rec in self.files.values() for s in rec.symbols if n in s.name.lower()]

    def ranked_files(self, focus_files: list[str] | None = None, limit: int = 20) -> list[dict]:
        """Rank files by graph centrality and optional task focus.

        This is a stdlib adaptation of repo-map ranking: dependency edges are
        weighted, PageRank-like iterations establish centrality, and focus
        files plus direct neighbors receive deterministic boosts.
        """
        edges = self.dependency_edges()
        nodes = set(self.files)
        for source, targets in edges.items():
            nodes.add(source)
            nodes.update(targets)
        if not nodes:
            return []

        scores = {node: 1.0 / len(nodes) for node in nodes}
        damping = 0.85
        for _ in range(100):
            next_scores = {node: (1.0 - damping) / len(nodes) for node in nodes}
            for source in nodes:
                targets = sorted(edges.get(source, set()) & nodes)
                if not targets:
                    continue
                share = damping * scores[source] / len(targets)
                for target in targets:
                    next_scores[target] += share
            delta = sum(abs(next_scores[node] - scores[node]) for node in nodes)
            scores = next_scores
            if delta < 1e-6:
                break

        focused = {p.replace("\\", "/").lstrip("./") for p in (focus_files or [])}
        neighbors: set[str] = set()
        for focus in focused:
            if focus in scores:
                scores[focus] *= 100.0
            for source, targets in edges.items():
                if source == focus:
                    neighbors.update(targets)
                if focus in targets:
                    neighbors.add(source)
        for neighbor in neighbors:
            if neighbor in scores:
                scores[neighbor] *= 10.0

        hot = set(self.git_hot_files)
        ranked = sorted(nodes, key=lambda node: (-scores[node], node))
        return [{"path": node, "score": scores[node], "recent_hotspot": node in hot}
                for node in ranked[:max(0, limit)]]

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

    def change_impact_detailed(self, changed: list[str], max_depth: int = 3) -> dict:
        """Dependents + affected tests per changed file, with confidence labels.

        ``dependents_confidence`` is ``heuristic`` because cross-language
        extraction is name/import matching, not a type-checked graph: a
        suggested-impact list is a review aid, never proof a change is safe.
        """
        base = self.change_impact(changed, max_depth=max_depth)
        return {
            rel: {
                "dependents": deps,
                "tests": sorted({t for dep in deps for t in self.tests_for(dep)}
                                | set(self.tests_for(rel))),
                "dependents_confidence": "heuristic",
            }
            for rel, deps in base.items()
        }

    def blast_radius(self, changed: str, max_depth: int = 3, visit_limit: int = 100) -> dict:
        """Best-effort reverse-dependency closure with citations and confidence."""
        normalized = changed.replace("\\", "/").lstrip("./")
        if normalized not in self.files:
            return {"root": normalized, "nodes": [], "edges": [], "confidence": "unknown", "visit_limit": visit_limit}
        reverse = self.dependents()
        nodes: list[str] = [normalized]
        edges: list[dict] = []
        seen = {normalized}
        frontier = {normalized}
        for depth in range(1, max_depth + 1):
            next_frontier: set[str] = set()
            for source in sorted(frontier):
                for dependent in sorted(reverse.get(source, set())):
                    if dependent in seen:
                        continue
                    seen.add(dependent)
                    next_frontier.add(dependent)
                    nodes.append(dependent)
                    edges.append({
                        "from": source,
                        "to": dependent,
                        "type": "import/dependency",
                        "confidence": "heuristic",
                        "depth": depth,
                        "citation": f"[cite:{dependent}:1-1]",
                    })
                    if len(seen) >= visit_limit:
                        return {"root": normalized, "nodes": nodes[:visit_limit], "edges": edges, "confidence": "heuristic", "visit_limit": visit_limit}
            frontier = next_frontier
            if not frontier:
                break
        return {"root": normalized, "nodes": nodes, "edges": edges, "confidence": "heuristic", "visit_limit": visit_limit}

    def change_impact(self, changed: list[str], max_depth: int = 3) -> dict[str, list[str]]:
        """Transitive dependents (depth-limited). See change_impact_detailed."""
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
            lines = _read_indexed_file(root, rel).splitlines()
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
            if score == 0:
                continue  # relevance-gated: no match, no context padding
            text = _read_indexed_file(root, rel)
            chunk = text[: max(0, budget_chars - used)]
            end_line = max(1, len(chunk.splitlines()))
            used += len(chunk)
            packed.append({"file": rel, "score": score, "chars": len(chunk),
                           "symbols": [s.name for s in self.files[rel].symbols],
                           "text_truncated": len(text) > len(chunk),
                           "text": chunk,
                           "citation": f"[cite:{rel}:1-{end_line}]"})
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
    "kotlin": re.compile(r"^\s*(?:private\s+|internal\s+|public\s+|protected\s+|override\s+|suspend\s+|data\s+|sealed\s+|open\s+|abstract\s+)*(class|interface|object|fun)\s+(?:[A-Za-z_][A-Za-z0-9_<>?]*\.)?([A-Za-z_][A-Za-z0-9_]*)"),
    "java": re.compile(r"^\s*(?:public\s+|private\s+|protected\s+|static\s+|final\s+|abstract\s+)*(class|interface|enum)\s+([A-Za-z_][A-Za-z0-9_]*)"),
    "typescript": re.compile(r"^\s*(?:export\s+)?(?:default\s+)?(?:class|interface|function|const|let|type|enum)\s+([A-Za-z_][A-Za-z0-9_]*)"),
    "javascript": re.compile(r"^\s*(?:export\s+)?(?:class|function|const|let)\s+([A-Za-z_][A-Za-z0-9_]*)"),
    "go": re.compile(r"^func\s+(?:\([^)]*\)\s*)?([A-Za-z_][A-Za-z0-9_]*)"),
    "rust": re.compile(r"^\s*(?:pub\s+)?(?:fn|struct|enum|trait)\s+([A-Za-z_][A-Za-z0-9_]*)"),
    "ruby": re.compile(r"^\s*(?:def|class|module)\s+([A-Za-z_][A-Za-z0-9_]*)"),
    "swift": re.compile(r"^\s*(?:public\s+|private\s+|internal\s+|fileprivate\s+|open\s+|final\s+|static\s+|override\s+)*(class|struct|enum|protocol|func)\s+([A-Za-z_][A-Za-z0-9_]*)"),
    "csharp": re.compile(r"^\s*(?:public\s+|private\s+|protected\s+|internal\s+|static\s+|abstract\s+|sealed\s+|partial\s+)*(class|interface|enum|struct|record)\s+([A-Za-z_][A-Za-z0-9_]*)"),
    "sql": re.compile(r"(?i)^\s*CREATE\s+(?:OR\s+REPLACE\s+)?(?:TABLE|VIEW|FUNCTION|PROCEDURE|INDEX|SCHEMA)\s+(?:IF\s+NOT\s+EXISTS\s+)?([A-Za-z_][A-Za-z0-9_.]*)"),
    "shell": re.compile(r"^\s*(?:function\s+)?([A-Za-z_][A-Za-z0-9_-]*)\s*\(\s*\)\s*\{"),
}
_LANG_ALIAS = {"tsx": "typescript", "cpp": "c"}
_KIND_MAP = {"fun": "function", "fn": "function", "function": "function", "const": "variable",
            "let": "variable", "type": "class", "record": "class", "module": "class"}
_METHOD_RX = re.compile(
    r"^\s*(?:public\s+|private\s+|protected\s+|internal\s+|static\s+|final\s+|"
    r"abstract\s+|virtual\s+|override\s+|inline\s+|extern\s+|func\s+)*"
    r"[A-Za-z_][A-Za-z0-9_<>,.\[\]\*\s]*?\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(")
_NON_METHODS = {"if", "for", "while", "switch", "catch", "return", "new", "sizeof", "func", "fn", "def"}
_JS_IMPORT_RX = re.compile(r"(?:from|import|require\s*\()\s*['\"]([^'\"]+)['\"]")
_GO_IMPORT_RX = re.compile(r'^\s*(?:import\s+)?(?:[A-Za-z0-9_.]+\s+)?"([^"]+)"')
_RUST_USE_RX = re.compile(r"^\s*use\s+([A-Za-z_][A-Za-z0-9_:]*)")
_C_DEF_RX = re.compile(r"^\s*(?:class|struct|namespace)\s+([A-Za-z_][A-Za-z0-9_]*)")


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
    rx = _DEF_RX.get(language) or _DEF_RX.get(_LANG_ALIAS.get(language, ""))
    seen_at_line: set[tuple[str, int]] = set()
    for i, line in enumerate(text.splitlines(), 1):
        if language in {"kotlin", "java", "csharp", "swift"}:
            m = re.match(r"^\s*(?:import|using)\s+(?:static\s+)?([A-Za-z_][\w.]*)", line)
            if m:
                imports.append(m.group(1))
        elif language in {"typescript", "tsx", "javascript"}:
            for m in _JS_IMPORT_RX.finditer(line):
                imports.append(m.group(1))
        elif language == "go":
            m = _GO_IMPORT_RX.match(line)
            if m:
                imports.append(m.group(1))
        elif language == "rust":
            m = _RUST_USE_RX.match(line)
            if m:
                imports.append(m.group(1))
        elif language == "sql":
            m = re.search(r"(?i)\bFROM\s+([A-Za-z_][A-Za-z0-9_.]*)", line)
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
                    name = groups[0]
                    kind = "class" if language == "sql" else "function"
                symbols.append(Symbol(name, kind, rel, i))
                seen_at_line.add((name, i))
        if language == "cpp":
            m = _C_DEF_RX.match(line)
            if m:
                symbols.append(Symbol(m.group(1), "class", rel, i))
                seen_at_line.add((m.group(1), i))
        if language in {"java", "csharp", "c", "cpp", "swift"}:
            m = _METHOD_RX.match(line)
            if m and m.group(1) not in _NON_METHODS and (m.group(1), i) not in seen_at_line:
                symbols.append(Symbol(m.group(1), "method", rel, i))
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
    root_resolved = root.resolve()
    # Python 3.12 does not accept recurse_symlinks on pathlib traversal.
    # os.walk(followlinks=False) never descends into symlinked directories,
    # preventing hangs through symlink cycles, while still visiting every
    # regular file in deterministic sorted order.
    paths: list[Path] = []
    for dirpath, _dirnames, filenames in os.walk(root, followlinks=False):
        for name in filenames:
            paths.append(Path(dirpath) / name)
    for path in sorted(paths):
        try:
            if not path.is_file():
                continue
            resolved = path.resolve()
        except OSError:
            continue  # vanished mid-scan (build in progress); next index sees it
        if resolved in exclude:
            continue  # e.g. the index cache itself (would self-invalidate)
        if not resolved.is_relative_to(root_resolved):
            continue  # symlink escape: never index content outside the root
        rel_parts = path.relative_to(root).parts
        if any(part in SKIP_DIRS for part in rel_parts):
            continue
        if path.suffix.lower() in SKIP_SUFFIXES:
            continue
        if path.stat().st_size > MAX_INDEXED_FILE_BYTES:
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
