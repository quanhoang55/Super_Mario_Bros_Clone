"""Atomic JSON Save/Load storage adapter implementing ISaveStorage."""

from __future__ import annotations

import json
import os
from pathlib import Path

from source.core.exceptions import SaveCorruptedError
from source.core.ports import ISaveStorage
from source.core.save import SaveGame

DEFAULT_SAVES_DIR = Path(__file__).resolve().parents[2] / "resources" / "data" / "saves"


class JsonSaveStorage(ISaveStorage):
    """Persists SaveGame snapshots atomically via .tmp -> os.replace()."""

    def __init__(self, saves_dir: Path | None = None) -> None:
        self.saves_dir = saves_dir or DEFAULT_SAVES_DIR

    def _slot_path(self, slot: int) -> Path:
        if slot < 1:
            raise SaveCorruptedError(f"Save slot must be >= 1, got {slot}")
        return self.saves_dir / f"save_slot_{slot}.json"

    def save(self, slot: int, data: SaveGame) -> None:
        data.validate()
        self.saves_dir.mkdir(parents=True, exist_ok=True)
        target = self._slot_path(slot)
        tmp_path = target.with_suffix(".json.tmp")
        payload = json.dumps(data.to_dict(), indent=2)
        try:
            with tmp_path.open("w", encoding="utf-8") as fh:
                fh.write(payload)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp_path, target)
        except OSError as exc:
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
            raise SaveCorruptedError(f"Failed writing save slot {slot}: {exc}") from exc

    def load(self, slot: int) -> SaveGame:
        target = self._slot_path(slot)
        if not target.exists():
            raise SaveCorruptedError(f"Save slot {slot} does not exist")
        try:
            raw_text = target.read_text(encoding="utf-8")
            parsed = json.loads(raw_text)
        except (OSError, json.JSONDecodeError) as exc:
            raise SaveCorruptedError(
                f"Corrupted save file in slot {slot}: {exc}"
            ) from exc
        return SaveGame.from_dict(parsed)

    def exists(self, slot: int) -> bool:
        try:
            return self._slot_path(slot).exists()
        except SaveCorruptedError:
            return False

    def delete(self, slot: int) -> None:
        target = self._slot_path(slot)
        if target.exists():
            target.unlink()
