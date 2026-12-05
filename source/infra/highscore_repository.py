"""Top-10 HighScore & MatchStats repository per game mode."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

DEFAULT_HIGHSCORES_PATH = (
    Path(__file__).resolve().parents[2] / "resources" / "data" / "highscores.json"
)


@dataclass(frozen=True, slots=True)
class HighScoreEntry:
    """Single Top-10 leaderboard record with match statistics."""

    player_name: str
    score: int
    mode_id: str
    level_id: str
    clear_time: float
    medal: str
    enemies_defeated: int
    recorded_at: str

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> HighScoreEntry:
        return cls(
            player_name=str(data.get("player_name", "MARIO")),
            score=int(data.get("score", 0)),
            mode_id=str(data.get("mode_id", "campaign")),
            level_id=str(data.get("level_id", "level_1")),
            clear_time=float(data.get("clear_time", 0.0)),
            medal=str(data.get("medal", "NONE")),
            enemies_defeated=int(data.get("enemies_defeated", 0)),
            recorded_at=str(data.get("recorded_at", "")),
        )


class HighScoreRepository:
    """Persists Top-10 high scores per mode atomically."""

    MAX_ENTRIES_PER_MODE = 10

    def __init__(self, file_path: Path | None = None) -> None:
        self.file_path = file_path or DEFAULT_HIGHSCORES_PATH

    def _read_all(self) -> dict[str, list[HighScoreEntry]]:
        if not self.file_path.exists():
            return {}
        try:
            raw = json.loads(self.file_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
        if not isinstance(raw, dict):
            return {}
        result: dict[str, list[HighScoreEntry]] = {}
        for mode_id, entries in raw.items():
            if isinstance(entries, list):
                result[str(mode_id)] = [
                    HighScoreEntry.from_dict(item)
                    for item in entries
                    if isinstance(item, dict)
                ]
        return result

    def _write_all(self, data: dict[str, list[HighScoreEntry]]) -> None:
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        serializable = {
            mode_id: [asdict(entry) for entry in entries]
            for mode_id, entries in data.items()
        }
        tmp = self.file_path.with_suffix(".json.tmp")
        with tmp.open("w", encoding="utf-8") as fh:
            fh.write(json.dumps(serializable, indent=2))
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, self.file_path)

    def get_top_scores(self, mode_id: str) -> list[HighScoreEntry]:
        data = self._read_all()
        entries = data.get(mode_id, [])
        return sorted(entries, key=lambda e: (-e.score, e.clear_time))[
            : self.MAX_ENTRIES_PER_MODE
        ]

    def record_score(
        self,
        mode_id: str,
        level_id: str,
        score: int,
        clear_time: float,
        enemies_defeated: int,
        medal: str = "NONE",
        player_name: str = "MARIO",
    ) -> list[HighScoreEntry]:
        data = self._read_all()
        entries = data.get(mode_id, [])
        entries.append(
            HighScoreEntry(
                player_name=player_name,
                score=max(0, int(score)),
                mode_id=mode_id,
                level_id=level_id,
                clear_time=round(max(0.0, clear_time), 2),
                medal=medal,
                enemies_defeated=max(0, int(enemies_defeated)),
                recorded_at=datetime.now(UTC).isoformat(timespec="seconds"),
            )
        )
        entries = sorted(entries, key=lambda e: (-e.score, e.clear_time))[
            : self.MAX_ENTRIES_PER_MODE
        ]
        data[mode_id] = entries
        self._write_all(data)
        return entries
