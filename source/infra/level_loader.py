"""JSON loader and schema validator for levels, balance.json, and modes.json."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from source.core.exceptions import InvalidLevelDataError
from source.core.level import (
    VALID_TILE_THEMES,
    BalanceConfig,
    Checkpoint,
    EnemySpawn,
    FireStickSpawn,
    ItemSpawn,
    LevelData,
    LevelSummary,
    ModeConfig,
    MovingPlatform,
    TileMap,
    TileType,
    WarpZone,
)
from source.core.math2d import AABB
from source.core.ports import ILevelLoader

DEFAULT_RESOURCES_DIR = Path(__file__).resolve().parents[2] / "resources"


class JsonLevelLoader(ILevelLoader):
    """Loads and validates level, balance, and mode JSON definitions."""

    def __init__(self, resources_dir: Path | None = None) -> None:
        self.resources_dir = resources_dir or DEFAULT_RESOURCES_DIR
        self.data_dir = self.resources_dir / "data"
        self.levels_dir = self.data_dir / "levels"

    def _read_json(self, path: Path) -> Any:
        if not path.exists():
            raise InvalidLevelDataError(f"Missing required data file: {path}")
        try:
            text = path.read_text(encoding="utf-8")
            return json.loads(text)
        except (OSError, json.JSONDecodeError) as exc:
            raise InvalidLevelDataError(f"Failed to parse JSON at {path}: {exc}") from exc

    def load_balance(self) -> BalanceConfig:
        raw = self._read_json(self.data_dir / "balance.json")
        if not isinstance(raw, dict):
            raise InvalidLevelDataError("balance.json must be a JSON object")
        required = (
            "tile_size",
            "gravity",
            "max_fall_speed",
            "player_walk_speed",
            "player_run_speed",
            "player_accel",
            "player_friction",
            "player_jump_velocity",
            "player_stomp_bounce",
            "invincible_duration",
            "star_duration",
            "freeze_duration",
            "fireball_speed",
            "iceball_speed",
            "bowser_hp",
            "bowser_enrage_ratio",
            "default_time_limit",
        )
        for key in required:
            if key not in raw:
                raise InvalidLevelDataError(f"Missing balance.json key: '{key}'")
        try:
            tile_size = int(raw["tile_size"])
            if tile_size <= 0:
                raise InvalidLevelDataError("balance.json tile_size must be positive")
            scores = {str(k): int(v) for k, v in raw.get("scores", {}).items()}
            return BalanceConfig(
                tile_size=tile_size,
                gravity=float(raw["gravity"]),
                max_fall_speed=float(raw["max_fall_speed"]),
                player_walk_speed=float(raw["player_walk_speed"]),
                player_run_speed=float(raw["player_run_speed"]),
                player_accel=float(raw["player_accel"]),
                player_friction=float(raw["player_friction"]),
                player_jump_velocity=float(raw["player_jump_velocity"]),
                player_stomp_bounce=float(raw["player_stomp_bounce"]),
                invincible_duration=float(raw["invincible_duration"]),
                star_duration=float(raw["star_duration"]),
                freeze_duration=float(raw["freeze_duration"]),
                fireball_speed=float(raw["fireball_speed"]),
                iceball_speed=float(raw["iceball_speed"]),
                bowser_hp=int(raw["bowser_hp"]),
                bowser_enrage_ratio=float(raw["bowser_enrage_ratio"]),
                default_time_limit=float(raw["default_time_limit"]),
                scores=scores,
            )
        except (TypeError, ValueError) as exc:
            raise InvalidLevelDataError(f"Invalid balance.json value: {exc}") from exc

    def load_modes(self) -> list[ModeConfig]:
        raw = self._read_json(self.data_dir / "modes.json")
        if not isinstance(raw, dict) or not isinstance(raw.get("modes"), list):
            raise InvalidLevelDataError("modes.json must contain a 'modes' list")
        result: list[ModeConfig] = []
        for entry in raw["modes"]:
            if not isinstance(entry, dict):
                raise InvalidLevelDataError("Each mode entry must be an object")
            for key in ("mode_id", "name", "description", "level_ids"):
                if key not in entry:
                    raise InvalidLevelDataError(f"Missing mode key: '{key}'")
            thresholds = {str(k): float(v) for k, v in entry.get("medal_thresholds", {}).items()}
            override = entry.get("time_limit_override")
            result.append(
                ModeConfig(
                    mode_id=str(entry["mode_id"]),
                    name=str(entry["name"]),
                    description=str(entry["description"]),
                    level_ids=[str(lid) for lid in entry["level_ids"]],
                    time_limit_override=float(override) if override is not None else None,
                    medal_thresholds=thresholds,
                    boss_rush_stages=int(entry.get("boss_rush_stages", 4)),
                )
            )
        return result

    def list_levels(self) -> list[LevelSummary]:
        if not self.levels_dir.exists():
            raise InvalidLevelDataError(f"Levels directory missing: {self.levels_dir}")
        summaries: list[LevelSummary] = []
        for path in sorted(self.levels_dir.glob("*.json")):
            raw = self._read_json(path)
            if not isinstance(raw, dict):
                raise InvalidLevelDataError(f"Level file {path.name} must be an object")
            summaries.append(
                LevelSummary(
                    level_id=str(raw.get("level_id", path.stem)),
                    name=str(raw.get("name", path.stem)),
                    theme=str(raw.get("theme", "overworld")),
                    time_limit=float(raw.get("time_limit", 300.0)),
                    is_boss_level=bool(raw.get("is_boss_level", False)),
                )
            )
        return summaries

    def load_level(self, level_id: str) -> LevelData:
        path = self.levels_dir / f"{level_id}.json"
        if not path.exists():
            # Also search by matching level_id field inside levels/*.json
            matched: Path | None = None
            if self.levels_dir.exists():
                for candidate in sorted(self.levels_dir.glob("*.json")):
                    raw_cand = self._read_json(candidate)
                    if isinstance(raw_cand, dict) and raw_cand.get("level_id") == level_id:
                        matched = candidate
                        break
            if matched is None:
                raise InvalidLevelDataError(f"Level '{level_id}' not found")
            path = matched

        raw = self._read_json(path)
        return self.parse_level_dict(raw)

    def parse_level_dict(self, raw: Any) -> LevelData:
        if not isinstance(raw, dict):
            raise InvalidLevelDataError("Level root must be a JSON object")

        required = ("level_id", "name", "theme", "bgm", "tile_size", "time_limit", "spawn", "tiles")
        for key in required:
            if key not in raw:
                raise InvalidLevelDataError(f"Missing required level key: '{key}'")

        tiles_raw = raw["tiles"]
        if not isinstance(tiles_raw, list) or not tiles_raw:
            raise InvalidLevelDataError("Level 'tiles' must be a non-empty list of strings")

        expected_width = len(tiles_raw[0]) if isinstance(tiles_raw[0], str) else 0
        if expected_width <= 0:
            raise InvalidLevelDataError("Level 'tiles' rows must be non-empty strings")

        valid_chars = {t.value: t for t in TileType}
        grid: list[list[TileType]] = []
        flagpole_x: float | None = None
        axe_aabb: AABB | None = None
        tile_size = int(raw["tile_size"])
        if tile_size <= 0:
            raise InvalidLevelDataError("tile_size must be positive")

        for ty, row in enumerate(tiles_raw):
            if not isinstance(row, str) or len(row) != expected_width:
                raise InvalidLevelDataError(f"Non-rectangular tile row at y={ty}")
            parsed_row: list[TileType] = []
            for tx, ch in enumerate(row):
                if ch not in valid_chars:
                    raise InvalidLevelDataError(f"Unknown tile symbol '{ch}' at ({tx}, {ty})")
                t_type = valid_chars[ch]
                if t_type == TileType.FLAGPOLE and flagpole_x is None:
                    flagpole_x = float(tx * tile_size)
                elif t_type == TileType.AXE and axe_aabb is None:
                    axe_aabb = AABB(
                        tx * tile_size,
                        ty * tile_size,
                        float(tile_size),
                        float(tile_size),
                    )
                parsed_row.append(t_type)
            grid.append(parsed_row)

        time_limit = float(raw["time_limit"])
        if time_limit <= 0.0:
            raise InvalidLevelDataError("time_limit must be positive")

        spawn_raw = raw["spawn"]
        if not isinstance(spawn_raw, dict) or "x" not in spawn_raw or "y" not in spawn_raw:
            raise InvalidLevelDataError("Level 'spawn' must have 'x' and 'y'")

        block_contents: dict[tuple[int, int], str] = {}
        for item in raw.get("block_contents", []):
            block_contents[(int(item["tx"]), int(item["ty"]))] = str(item["content"])

        height = len(grid)
        tile_themes: dict[tuple[int, int], str] = {}
        for zone in raw.get("theme_zones", []):
            if not isinstance(zone, dict) or "theme" not in zone:
                raise InvalidLevelDataError("Each theme_zone must be an object with 'theme'")
            z_theme = str(zone["theme"])
            if z_theme not in VALID_TILE_THEMES:
                raise InvalidLevelDataError(f"Unknown tile theme '{z_theme}'")
            min_tx = max(0, int(zone.get("min_tx", 0)))
            max_tx = min(expected_width - 1, int(zone.get("max_tx", expected_width - 1)))
            min_ty = max(0, int(zone.get("min_ty", 0)))
            max_ty = min(height - 1, int(zone.get("max_ty", height - 1)))
            for zty in range(min_ty, max_ty + 1):
                for ztx in range(min_tx, max_tx + 1):
                    tile_themes[(ztx, zty)] = z_theme

        for entry in raw.get("tile_themes", []):
            if not isinstance(entry, dict) or "theme" not in entry:
                raise InvalidLevelDataError("Each tile_themes entry must be an object with 'theme'")
            t_theme = str(entry["theme"])
            if t_theme not in VALID_TILE_THEMES:
                raise InvalidLevelDataError(f"Unknown tile theme '{t_theme}'")
            if "tx1" in entry or "tx2" in entry or "ty1" in entry or "ty2" in entry:
                x1 = max(0, int(entry.get("tx1", 0)))
                x2 = min(expected_width - 1, int(entry.get("tx2", x1)))
                y1 = max(0, int(entry.get("ty1", 0)))
                y2 = min(height - 1, int(entry.get("ty2", y1)))
                for oty in range(y1, y2 + 1):
                    for otx in range(x1, x2 + 1):
                        tile_themes[(otx, oty)] = t_theme
            elif "tx" in entry and "ty" in entry:
                tile_themes[(int(entry["tx"]), int(entry["ty"]))] = t_theme
            else:
                raise InvalidLevelDataError(
                    "tile_themes entry must specify ('tx', 'ty') or ('tx1', 'tx2', 'ty1', 'ty2')"
                )

        tile_map = TileMap(
            grid=grid,
            tile_size=tile_size,
            block_contents=block_contents,
            tile_themes=tile_themes,
        )

        enemy_spawns = [
            EnemySpawn(
                enemy_type=str(e["type"]),
                x=float(e["tx"]) * tile_size if "tx" in e else float(e["x"]),
                y=float(e["ty"]) * tile_size if "ty" in e else float(e["y"]),
                facing=int(e.get("facing", -1)),
                hp=int(e["hp"]) if "hp" in e else None,
                enrage_ratio=float(e["enrage_ratio"]) if "enrage_ratio" in e else None,
                timer_offset=float(e.get("timer_offset", 0.0)),
            )
            for e in raw.get("enemies", [])
        ]

        item_spawns = [
            ItemSpawn(
                item_type=str(it["type"]),
                x=float(it["tx"]) * tile_size if "tx" in it else float(it["x"]),
                y=float(it["ty"]) * tile_size if "ty" in it else float(it["y"]),
            )
            for it in raw.get("items", [])
        ]

        fire_sticks = [
            FireStickSpawn(
                pivot_x=(float(fs["tx"]) + 0.5) * tile_size if "tx" in fs else float(fs["pivot_x"]),
                pivot_y=(float(fs["ty"]) + 0.5) * tile_size if "ty" in fs else float(fs["pivot_y"]),
                num_balls=int(fs.get("num_balls", 6)),
                spacing=float(fs.get("spacing", 14.0)),
                angular_speed=float(fs.get("angular_speed", 1.8)),
            )
            for fs in raw.get("fire_sticks", [])
        ]

        checkpoints = [
            Checkpoint(
                x=float(cp["tx"]) * tile_size if "tx" in cp else float(cp["x"]),
                y=float(cp["ty"]) * tile_size if "ty" in cp else float(cp["y"]),
            )
            for cp in raw.get("checkpoints", [])
        ]

        moving_platforms = [
            MovingPlatform(
                x=float(mp["tx"]) * tile_size if "tx" in mp else float(mp["x"]),
                y=float(mp["ty"]) * tile_size if "ty" in mp else float(mp["y"]),
                width=float(mp.get("width", tile_size * 3)),
                height=float(mp.get("height", 16.0)),
                dx=float(mp.get("dx", 1.0)),
                dy=float(mp.get("dy", 0.0)),
                range_px=float(mp.get("range_px", 96.0)),
                speed=float(mp.get("speed", 65.0)),
            )
            for mp in raw.get("moving_platforms", [])
        ]

        warp_zones = [
            WarpZone(
                entry_x=(
                    float(w["entry_tx"]) * tile_size if "entry_tx" in w else float(w["entry_x"])
                ),
                entry_y=(
                    float(w["entry_ty"]) * tile_size if "entry_ty" in w else float(w["entry_y"])
                ),
                dest_x=float(w["dest_tx"]) * tile_size if "dest_tx" in w else float(w["dest_x"]),
                dest_y=float(w["dest_ty"]) * tile_size if "dest_ty" in w else float(w["dest_y"]),
                requires_down=bool(w.get("requires_down", True)),
            )
            for w in raw.get("warp_zones", [])
        ]

        if "flagpole_tx" in raw:
            flagpole_x = float(raw["flagpole_tx"]) * tile_size

        return LevelData(
            level_id=str(raw["level_id"]),
            name=str(raw["name"]),
            theme=str(raw["theme"]),
            bgm=str(raw["bgm"]),
            tile_map=tile_map,
            time_limit=time_limit,
            spawn_x=(
                float(spawn_raw["x"]) * tile_size
                if spawn_raw.get("in_tiles")
                else float(spawn_raw["x"])
            ),
            spawn_y=(
                float(spawn_raw["y"]) * tile_size
                if spawn_raw.get("in_tiles")
                else float(spawn_raw["y"])
            ),
            flagpole_x=flagpole_x,
            axe_aabb=axe_aabb,
            is_boss_level=bool(raw.get("is_boss_level", False)),
            enemy_spawns=enemy_spawns,
            item_spawns=item_spawns,
            fire_sticks=fire_sticks,
            checkpoints=checkpoints,
            moving_platforms=moving_platforms,
            warp_zones=warp_zones,
        )
