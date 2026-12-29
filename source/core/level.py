"""Level structures, TileMap, Checkpoints, MovingPlatforms, and CameraWindow."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from source.core.math2d import AABB

VALID_TILE_THEMES: tuple[str, ...] = ("overworld", "underground", "athletic", "castle")


class TileType(StrEnum):
    """Tile identifiers used in the level grid."""

    EMPTY = "."
    GROUND = "#"
    BRICK = "B"
    QUESTION = "?"
    HARD_BLOCK = "H"
    PIPE_TOP_L = "["
    PIPE_TOP_R = "]"
    PIPE_BODY_L = "("
    PIPE_BODY_R = ")"
    LAVA = "~"
    BRIDGE = "="
    FLAGPOLE = "F"
    AXE = "A"
    USED_BLOCK = "U"

    @property
    def is_solid(self) -> bool:
        return self in {
            TileType.GROUND,
            TileType.BRICK,
            TileType.QUESTION,
            TileType.HARD_BLOCK,
            TileType.PIPE_TOP_L,
            TileType.PIPE_TOP_R,
            TileType.PIPE_BODY_L,
            TileType.PIPE_BODY_R,
            TileType.BRIDGE,
            TileType.USED_BLOCK,
        }


@dataclass(frozen=True, slots=True)
class BalanceConfig:
    """Externalized physics, combat, and scoring parameters from balance.json."""

    tile_size: int
    gravity: float
    max_fall_speed: float
    player_walk_speed: float
    player_run_speed: float
    player_accel: float
    player_friction: float
    player_jump_velocity: float
    player_stomp_bounce: float
    invincible_duration: float
    star_duration: float
    freeze_duration: float
    fireball_speed: float
    iceball_speed: float
    bowser_hp: int
    bowser_enrage_ratio: float
    default_time_limit: float
    scores: dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ModeConfig:
    """Playable mode configuration loaded from modes.json."""

    mode_id: str
    name: str
    description: str
    level_ids: list[str]
    time_limit_override: float | None = None
    medal_thresholds: dict[str, float] = field(default_factory=dict)
    boss_rush_stages: int = 4


@dataclass(frozen=True, slots=True)
class LevelSummary:
    """Metadata summary shown in Level Select UI."""

    level_id: str
    name: str
    theme: str
    time_limit: float
    is_boss_level: bool = False


@dataclass(frozen=True, slots=True)
class EnemySpawn:
    """Initial enemy spawn definition."""

    enemy_type: str
    x: float
    y: float
    facing: int = -1
    patrol_range: float = 0.0
    hp: int | None = None
    enrage_ratio: float | None = None
    timer_offset: float = 0.0


@dataclass(frozen=True, slots=True)
class ItemSpawn:
    """Initial loose item spawn definition."""

    item_type: str
    x: float
    y: float


@dataclass(frozen=True, slots=True)
class FireStickSpawn:
    """Rotating castle firebar hazard definition."""

    pivot_x: float
    pivot_y: float
    num_balls: int = 6
    spacing: float = 14.0
    angular_speed: float = 1.8


@dataclass(frozen=True, slots=True)
class Checkpoint:
    """Mid-level respawn checkpoint."""

    x: float
    y: float
    reached: bool = False


@dataclass(frozen=True, slots=True)
class WarpZone:
    """Warp pipe pair allowing transport to/from bonus areas."""

    entry_x: float
    entry_y: float
    dest_x: float
    dest_y: float
    requires_down: bool = True


@dataclass(slots=True)
class MovingPlatform:
    """Oscillating horizontal or vertical solid platform."""

    x: float
    y: float
    width: float
    height: float
    dx: float
    dy: float
    range_px: float
    speed: float
    origin_x: float = 0.0
    origin_y: float = 0.0
    progress: float = 0.0
    direction: int = 1
    delta_x: float = 0.0
    delta_y: float = 0.0

    def __post_init__(self) -> None:
        if self.origin_x == 0.0 and self.origin_y == 0.0:
            self.origin_x = self.x
            self.origin_y = self.y

    @property
    def aabb(self) -> AABB:
        return AABB(self.x, self.y, self.width, self.height)

    def update(self, dt: float) -> None:
        if self.range_px <= 0.0 or self.speed <= 0.0:
            self.delta_x = 0.0
            self.delta_y = 0.0
            return
        prev_x, prev_y = self.x, self.y
        self.progress += self.speed * dt * self.direction
        if self.progress >= self.range_px:
            self.progress = self.range_px
            self.direction = -1
        elif self.progress <= 0.0:
            self.progress = 0.0
            self.direction = 1
        self.x = self.origin_x + self.dx * self.progress
        self.y = self.origin_y + self.dy * self.progress
        self.delta_x = self.x - prev_x
        self.delta_y = self.y - prev_y


class TileMap:
    """2D grid of level tiles with interactive block contents."""

    def __init__(
        self,
        grid: list[list[TileType]],
        tile_size: int = 32,
        block_contents: dict[tuple[int, int], str] | None = None,
        tile_themes: dict[tuple[int, int], str] | None = None,
    ) -> None:
        self.grid = [row[:] for row in grid]
        self.tile_size = tile_size
        self.height = len(self.grid)
        self.width = len(self.grid[0]) if self.height > 0 else 0
        self.block_contents: dict[tuple[int, int], str] = dict(block_contents or {})
        self.tile_themes: dict[tuple[int, int], str] = dict(tile_themes or {})
        self.triggered_blocks: set[tuple[int, int]] = set()
        self.bridge_collapsed: bool = False

    def get_tile_theme(self, tx: int, ty: int, default_theme: str) -> str:
        """Return per-tile theme override or fall back to level default."""
        return self.tile_themes.get((tx, ty), default_theme)

    def set_tile_theme(self, tx: int, ty: int, theme: str) -> None:
        """Assign a theme override to a tile coordinate if in bounds."""
        if self.in_bounds(tx, ty):
            self.tile_themes[(tx, ty)] = theme

    @property
    def pixel_width(self) -> float:
        return float(self.width * self.tile_size)

    @property
    def pixel_height(self) -> float:
        return float(self.height * self.tile_size)

    def in_bounds(self, tx: int, ty: int) -> bool:
        return 0 <= ty < self.height and 0 <= tx < self.width

    def get_tile(self, tx: int, ty: int) -> TileType:
        if not self.in_bounds(tx, ty):
            return TileType.EMPTY
        return self.grid[ty][tx]

    def set_tile(self, tx: int, ty: int, tile: TileType) -> None:
        if self.in_bounds(tx, ty):
            self.grid[ty][tx] = tile

    def is_solid(self, tx: int, ty: int) -> bool:
        return self.get_tile(tx, ty).is_solid

    def tile_aabb(self, tx: int, ty: int) -> AABB:
        ts = float(self.tile_size)
        return AABB(tx * ts, ty * ts, ts, ts)

    def get_solid_rects_in_region(self, region: AABB) -> list[tuple[int, int, AABB]]:
        ts = self.tile_size
        min_tx = max(0, int(region.left // ts) - 1)
        max_tx = min(self.width - 1, int(region.right // ts) + 1)
        min_ty = max(0, int(region.top // ts) - 1)
        max_ty = min(self.height - 1, int(region.bottom // ts) + 1)
        result: list[tuple[int, int, AABB]] = []
        for ty in range(min_ty, max_ty + 1):
            for tx in range(min_tx, max_tx + 1):
                if self.is_solid(tx, ty):
                    result.append((tx, ty, self.tile_aabb(tx, ty)))
        return result

    def trigger_block(self, tx: int, ty: int, can_break_bricks: bool) -> tuple[str, str | None]:
        """Trigger a block bumped from below.

        Returns:
            (outcome, item_type_or_None) where outcome is 'item', 'coin', 'broken', or 'none'
        """
        tile = self.get_tile(tx, ty)
        coord = (tx, ty)
        if tile == TileType.QUESTION:
            if coord in self.triggered_blocks:
                return "none", None
            self.triggered_blocks.add(coord)
            self.set_tile(tx, ty, TileType.USED_BLOCK)
            content = self.block_contents.get(coord, "coin")
            if content == "coin":
                return "coin", None
            return "item", content
        if tile == TileType.BRICK:
            if coord in self.block_contents and coord not in self.triggered_blocks:
                self.triggered_blocks.add(coord)
                self.set_tile(tx, ty, TileType.USED_BLOCK)
                content = self.block_contents[coord]
                if content == "coin":
                    return "coin", None
                return "item", content
            if can_break_bricks:
                self.triggered_blocks.add(coord)
                self.set_tile(tx, ty, TileType.EMPTY)
                return "broken", None
            return "bump", None
        return "none", None

    def mark_triggered(self, coord: tuple[int, int]) -> None:
        tx, ty = coord
        self.triggered_blocks.add(coord)
        tile = self.get_tile(tx, ty)
        if tile in (TileType.QUESTION, TileType.BRICK):
            if tile == TileType.BRICK and coord not in self.block_contents:
                self.set_tile(tx, ty, TileType.EMPTY)
            else:
                self.set_tile(tx, ty, TileType.USED_BLOCK)

    def collapse_bridge(self) -> list[tuple[int, int]]:
        """Collapse all BRIDGE tiles (called when Bowser Axe switch is activated)."""
        collapsed: list[tuple[int, int]] = []
        self.bridge_collapsed = True
        for ty in range(self.height):
            for tx in range(self.width):
                if self.grid[ty][tx] in (TileType.BRIDGE, TileType.AXE):
                    self.grid[ty][tx] = TileType.EMPTY
                    collapsed.append((tx, ty))
        return collapsed


@dataclass(slots=True)
class LevelData:
    """Complete level descriptor loaded from JSON."""

    level_id: str
    name: str
    theme: str
    bgm: str
    tile_map: TileMap
    time_limit: float
    spawn_x: float
    spawn_y: float
    flagpole_x: float | None = None
    axe_aabb: AABB | None = None
    is_boss_level: bool = False
    enemy_spawns: list[EnemySpawn] = field(default_factory=list)
    item_spawns: list[ItemSpawn] = field(default_factory=list)
    fire_sticks: list[FireStickSpawn] = field(default_factory=list)
    checkpoints: list[Checkpoint] = field(default_factory=list)
    moving_platforms: list[MovingPlatform] = field(default_factory=list)
    warp_zones: list[WarpZone] = field(default_factory=list)


@dataclass(slots=True)
class CameraWindow:
    """Spatial viewport culling and activation window."""

    x: float = 0.0
    y: float = 0.0
    viewport_w: float = 800.0
    viewport_h: float = 480.0
    activation_margin: float = 160.0
    shake_timer: float = 0.0
    shake_intensity: float = 0.0

    def update(self, target_x: float, level_width_px: float, dt: float = 0.0) -> None:
        desired = target_x - self.viewport_w * 0.4
        max_x = max(0.0, level_width_px - self.viewport_w)
        # Classic SMB forward-biased smooth scroll (allows slight backtrack or clamp)
        self.x = max(0.0, min(max_x, desired))
        if self.shake_timer > 0.0:
            self.shake_timer = max(0.0, self.shake_timer - dt)
            if self.shake_timer == 0.0:
                self.shake_intensity = 0.0

    def trigger_shake(self, duration: float = 0.35, intensity: float = 6.0) -> None:
        self.shake_timer = max(self.shake_timer, duration)
        self.shake_intensity = max(self.shake_intensity, intensity)

    def is_active(self, box: AABB) -> bool:
        left_bound = self.x - self.activation_margin
        right_bound = self.x + self.viewport_w + self.activation_margin
        return box.right >= left_bound and box.left <= right_bound

    def is_offscreen_despawn(self, box: AABB, level_height_px: float) -> bool:
        if box.top > level_height_px + 64.0:
            return True
        if box.right < self.x - self.activation_margin * 2.0:
            return True
        return box.left > self.x + self.viewport_w + self.activation_margin * 2.5
