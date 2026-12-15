from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from mordecai.skill_security import scan_skill


@dataclass(frozen=True)
class Skill:
    name: str
    description: str
    body: str
    source: str
    root: Path
    enabled: bool = True
    security_reasons: tuple[str, ...] = ()

    def asset_path(self, relative: str) -> Path | None:
        if not relative or "\x00" in relative:
            return None
        assets = (self.root / "assets").resolve()
        candidate = (assets / relative).resolve()
        if candidate != assets and assets not in candidate.parents:
            return None
        if not candidate.is_file():
            return None
        return candidate


class SkillRegistry:
    """Discover bundled, user and project SKILL.md files with fail-closed precedence."""

    def __init__(
        self,
        bundled: Path | None = None,
        user: Path | None = None,
        project: Path | None = None,
    ) -> None:
        self.bundled = bundled
        self.user = user
        self.project = project

    def _discover(self, root: Path | None, source: str) -> dict[str, Skill]:
        if root is None:
            return {}
        root = root.resolve()
        if not root.is_dir():
            return {}
        discovered: dict[str, Skill] = {}
        for skill_file in root.rglob("SKILL.md"):
            skill_dir = skill_file.parent.resolve()
            if skill_dir != root and root not in skill_dir.parents:
                continue
            try:
                text = skill_file.read_text(encoding="utf-8")
            except OSError:
                continue
            parsed = self._parse(text)
            if parsed is None:
                continue
            name, description, body, enabled = parsed
            if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,127}", name.lower()) or not enabled:
                continue
            skill = Skill(
                name=name.lower(),
                description=description,
                body=body,
                source=source,
                root=skill_dir,
                enabled=True,
                security_reasons=scan_skill(name.lower(), description, body).reasons,
            )
            if not scan_skill(name.lower(), description, body).safe:
                continue
            discovered[skill.name] = skill
        return discovered

    @staticmethod
    def _parse(text: str) -> tuple[str, str, str, bool] | None:
        if not text.startswith("---\n"):
            return None
        end = text.find("\n---\n", 4)
        if end < 0:
            return None
        frontmatter = text[4:end]
        body = text[end + 5:].strip()
        fields: dict[str, str] = {}
        for line in frontmatter.splitlines():
            if ":" not in line:
                continue
            key, value = line.split(":", 1)
            fields[key.strip().lower()] = value.strip().strip('"\'')
        name = fields.get("name", "").strip()
        description = fields.get("description", "").strip()
        enabled = fields.get("enabled", "true").strip().lower() not in {"false", "0", "no", "off"}
        if not name or not description or not body:
            return None
        return name, description, body, enabled

    def snapshot(self) -> list[dict[str, object]]:
        merged = self._discover(self.bundled, "bundled")
        merged.update(self._discover(self.user, "user"))
        merged.update(self._discover(self.project, "project"))
        return [
            {"name": skill.name, "description": skill.description, "source": skill.source, "enabled": skill.enabled}
            for skill in sorted(merged.values(), key=lambda item: item.name)
        ]

    def get(self, name: str) -> Skill | None:
        return self._merged().get(name.strip().lower())

    def _merged(self) -> dict[str, Skill]:
        merged = self._discover(self.bundled, "bundled")
        merged.update(self._discover(self.user, "user"))
        merged.update(self._discover(self.project, "project"))
        return merged

    def render(self, name: str, variables: dict[str, str]) -> str | None:
        skill = self.get(name)
        if skill is None:
            return None
        rendered = skill.body
        for key, value in sorted(variables.items(), key=lambda item: len(item[0]), reverse=True):
            rendered = rendered.replace("{{" + key + "}}", str(value))
        return rendered
