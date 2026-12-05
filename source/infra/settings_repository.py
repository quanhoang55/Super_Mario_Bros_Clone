"""Audio and display settings JSON persistence."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

DEFAULT_SETTINGS_PATH = (
    Path(__file__).resolve().parents[2] / "resources" / "data" / "settings.json"
)


@dataclass(slots=True)
class GameSettings:
    """User-configurable audio and display settings."""

    musicVolume: float = 0.7
    sfxVolume: float = 0.85
    fullscreen: bool = False

    def clamped(self) -> GameSettings:
        return GameSettings(
            musicVolume=max(0.0, min(1.0, float(self.musicVolume))),
            sfxVolume=max(0.0, min(1.0, float(self.sfxVolume))),
            fullscreen=bool(self.fullscreen),
        )


class SettingsRepository:
    """Loads and atomically saves GameSettings to settings.json."""

    def __init__(self, file_path: Path | None = None) -> None:
        self.file_path = file_path or DEFAULT_SETTINGS_PATH

    def load(self) -> GameSettings:
        if not self.file_path.exists():
            return GameSettings()
        try:
            raw = json.loads(self.file_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return GameSettings()
        if not isinstance(raw, dict):
            return GameSettings()
        return GameSettings(
            musicVolume=float(raw.get("musicVolume", 0.7)),
            sfxVolume=float(raw.get("sfxVolume", 0.85)),
            fullscreen=bool(raw.get("fullscreen", False)),
        ).clamped()

    def save(self, settings: GameSettings) -> None:
        clean = settings.clamped()
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.file_path.with_suffix(".json.tmp")
        with tmp.open("w", encoding="utf-8") as fh:
            fh.write(json.dumps(asdict(clean), indent=2))
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, self.file_path)
