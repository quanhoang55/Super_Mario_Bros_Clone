"""Save game snapshot dataclasses, serialization, and schema validation."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from source.core.exceptions import SaveCorruptedError, SaveVersionMismatchError

SAVE_SCHEMA_VERSION = 1


@dataclass(frozen=True, slots=True)
class PlayerSnapshot:
    """Immutable snapshot of player state for persistence."""

    x: float
    y: float
    vx: float
    vy: float
    form: str
    facing: int
    invincible_timer: float
    star_timer: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "x": self.x,
            "y": self.y,
            "vx": self.vx,
            "vy": self.vy,
            "form": self.form,
            "facing": self.facing,
            "invincible_timer": self.invincible_timer,
            "star_timer": self.star_timer,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PlayerSnapshot:
        required = ("x", "y", "vx", "vy", "form", "facing", "invincible_timer")
        for key in required:
            if key not in data:
                raise SaveCorruptedError(f"Missing player snapshot field: '{key}'")
        try:
            facing = int(data["facing"])
            if facing not in (-1, 1):
                raise SaveCorruptedError(f"Invalid player facing: {facing}")
            return cls(
                x=float(data["x"]),
                y=float(data["y"]),
                vx=float(data["vx"]),
                vy=float(data["vy"]),
                form=str(data["form"]),
                facing=facing,
                invincible_timer=max(0.0, float(data["invincible_timer"])),
                star_timer=max(0.0, float(data.get("star_timer", 0.0))),
            )
        except (TypeError, ValueError) as exc:
            raise SaveCorruptedError(f"Invalid player snapshot data: {exc}") from exc


@dataclass(frozen=True, slots=True)
class EnemySnapshot:
    """Immutable snapshot of an active enemy for persistence."""

    enemy_type: str
    x: float
    y: float
    vx: float
    vy: float
    state: str
    hp: int
    frozen_timer: float = 0.0
    freeze_count: int = 0
    facing: int = -1

    def to_dict(self) -> dict[str, Any]:
        return {
            "enemy_type": self.enemy_type,
            "x": self.x,
            "y": self.y,
            "vx": self.vx,
            "vy": self.vy,
            "state": self.state,
            "hp": self.hp,
            "frozen_timer": self.frozen_timer,
            "freeze_count": self.freeze_count,
            "facing": self.facing,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> EnemySnapshot:
        required = ("enemy_type", "x", "y", "vx", "vy", "state", "hp")
        for key in required:
            if key not in data:
                raise SaveCorruptedError(f"Missing enemy snapshot field: '{key}'")
        try:
            facing = int(data.get("facing", -1))
            if facing not in (-1, 1):
                facing = -1
            return cls(
                enemy_type=str(data["enemy_type"]),
                x=float(data["x"]),
                y=float(data["y"]),
                vx=float(data["vx"]),
                vy=float(data["vy"]),
                state=str(data["state"]),
                hp=int(data["hp"]),
                frozen_timer=max(0.0, float(data.get("frozen_timer", 0.0))),
                freeze_count=max(0, int(data.get("freeze_count", 0))),
                facing=facing,
            )
        except (TypeError, ValueError) as exc:
            raise SaveCorruptedError(f"Invalid enemy snapshot data: {exc}") from exc


@dataclass(frozen=True, slots=True)
class SaveGame:
    """Complete serialized game session state."""

    schema_version: int
    level_id: str
    mode_id: str
    score: int
    coins: int
    lives: int
    time_left: float
    camera_x: float
    player: PlayerSnapshot
    enemies: list[EnemySnapshot] = field(default_factory=list)
    triggered_blocks: list[tuple[int, int]] = field(default_factory=list)
    boss_rush_stage: int = 0
    level_start_score: int = 0

    def validate(self) -> None:
        """Validate schema version and domain constraints."""
        if self.schema_version != SAVE_SCHEMA_VERSION:
            raise SaveVersionMismatchError(
                f"Expected save schema v{SAVE_SCHEMA_VERSION}, got v{self.schema_version}"
            )
        if not self.level_id or not self.mode_id:
            raise SaveCorruptedError("SaveGame requires non-empty level_id and mode_id")
        if not (0 <= self.lives <= 99):
            raise SaveCorruptedError(f"Invalid lives count in save: {self.lives}")
        if not (0 <= self.coins <= 99):
            raise SaveCorruptedError(f"Invalid coins count in save: {self.coins}")
        if self.score < 0 or self.time_left < 0.0:
            raise SaveCorruptedError("Score and time_left must be non-negative")

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "level_id": self.level_id,
            "mode_id": self.mode_id,
            "score": self.score,
            "coins": self.coins,
            "lives": self.lives,
            "time_left": self.time_left,
            "camera_x": self.camera_x,
            "player": self.player.to_dict(),
            "enemies": [enemy.to_dict() for enemy in self.enemies],
            "triggered_blocks": [[bx, by] for bx, by in self.triggered_blocks],
            "boss_rush_stage": self.boss_rush_stage,
            "level_start_score": self.level_start_score,
        }

    @classmethod
    def from_dict(cls, data: Any) -> SaveGame:
        if not isinstance(data, dict):
            raise SaveCorruptedError("Save root must be a JSON object")
        if "schema_version" not in data:
            raise SaveCorruptedError("Missing 'schema_version' in save file")
        try:
            version = int(data["schema_version"])
        except (TypeError, ValueError) as exc:
            raise SaveCorruptedError(f"Invalid schema_version: {exc}") from exc

        if version != SAVE_SCHEMA_VERSION:
            raise SaveVersionMismatchError(
                f"Expected save schema v{SAVE_SCHEMA_VERSION}, got v{version}"
            )

        required = (
            "level_id",
            "mode_id",
            "score",
            "coins",
            "lives",
            "time_left",
            "camera_x",
            "player",
            "enemies",
            "triggered_blocks",
        )
        for key in required:
            if key not in data:
                raise SaveCorruptedError(f"Missing required save field: '{key}'")

        if not isinstance(data["player"], dict):
            raise SaveCorruptedError("'player' field must be an object")
        if not isinstance(data["enemies"], list):
            raise SaveCorruptedError("'enemies' field must be a list")
        if not isinstance(data["triggered_blocks"], list):
            raise SaveCorruptedError("'triggered_blocks' field must be a list")

        try:
            player = PlayerSnapshot.from_dict(data["player"])
            enemies = [
                EnemySnapshot.from_dict(item)
                if isinstance(item, dict)
                else _raise_corrupt("Each enemy entry must be an object")
                for item in data["enemies"]
            ]
            triggered: list[tuple[int, int]] = []
            for coord in data["triggered_blocks"]:
                if not isinstance(coord, (list, tuple)) or len(coord) != 2:
                    raise SaveCorruptedError("Invalid triggered_blocks coordinate")
                triggered.append((int(coord[0]), int(coord[1])))

            save = cls(
                schema_version=version,
                level_id=str(data["level_id"]),
                mode_id=str(data["mode_id"]),
                score=int(data["score"]),
                coins=int(data["coins"]),
                lives=int(data["lives"]),
                time_left=float(data["time_left"]),
                camera_x=float(data["camera_x"]),
                player=player,
                enemies=enemies,
                triggered_blocks=triggered,
                boss_rush_stage=int(data.get("boss_rush_stage", 0)),
                level_start_score=max(0, int(data.get("level_start_score", 0))),
            )
            save.validate()
            return save
        except (TypeError, ValueError) as exc:
            raise SaveCorruptedError(f"Corrupted save values: {exc}") from exc


def _raise_corrupt(msg: str) -> Any:
    raise SaveCorruptedError(msg)
