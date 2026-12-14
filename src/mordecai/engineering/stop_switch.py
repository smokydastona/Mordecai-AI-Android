"""Global engineering execution stop switch."""

from __future__ import annotations

import time
from pathlib import Path


class EngineeringStopSwitch:
    def __init__(self, state_dir: Path) -> None:
        self.state_dir = Path(state_dir).resolve()
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.stop_path = self.state_dir / "STOP"

    def is_stopped(self) -> bool:
        return self.stop_path.is_file()

    def activate(self, reason: str = "operator stop") -> dict:
        reason = reason.strip() or "operator stop"
        tmp = self.stop_path.with_suffix(".STOP.tmp")
        tmp.write_text(f"{reason}\n{time.time():.3f}\n", encoding="utf-8")
        tmp.replace(self.stop_path)
        return {"stopped": True, "reason": reason, "stop_file": str(self.stop_path)}

    def clear(self) -> dict:
        if self.stop_path.exists():
            self.stop_path.unlink()
        return {"stopped": False, "stop_file": str(self.stop_path)}

    def status(self) -> dict:
        if not self.stop_path.is_file():
            return {"stopped": False, "reason": None}
        try:
            lines = self.stop_path.read_text(encoding="utf-8").splitlines()
        except OSError:
            return {"stopped": True, "reason": "unreadable stop state"}
        return {"stopped": True, "reason": lines[0] if lines else "operator stop"}
