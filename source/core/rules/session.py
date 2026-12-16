"""GameSession fixed-step simulation, domain events, and Observer notifications."""

from __future__ import annotations

from typing import Any

# Ensure all @register_enemy and @register_item decorators execute on core import
import source.core.entities.boss  # noqa: F401
import source.core.entities.enemy  # noqa: F401
import source.core.entities.items  # noqa: F401
from source.core.entities.base import Direction, EnemyState, GameState
from source.core.entities.enemy import EnemyEntity
from source.core.entities.items import ItemEntity
from source.core.entities.player import PlayerEntity
from source.core.entities.projectiles import (
    FireBall,
    FireStick,
    IceBall,
    ProjectileEntity,
)
from source.core.entities.registry import create_enemy, create_item
from source.core.level import BalanceConfig, CameraWindow, Checkpoint, LevelData
from source.core.math2d import Vector2D
from source.core.ports import (
    HudSnapshot,
    IAudioService,
    IHudObserver,
    IInputProvider,
    ILevelLoader,
    InputState,
    ISaveStorage,
)
from source.core.rules.collision import CollisionSolver
from source.core.rules.rule_engine import MarioRuleEngine
from source.core.save import SAVE_SCHEMA_VERSION, SaveGame

# Add default polymorphic boss_status and on_bridge_collapse hooks onto EnemyEntity cleanly
if not hasattr(EnemyEntity, "on_bridge_collapse"):

    def _default_on_bridge_collapse(self: EnemyEntity, session: GameSession) -> int:
        return 0

    EnemyEntity.on_bridge_collapse = _default_on_bridge_collapse  # type: ignore[attr-defined]

if not hasattr(EnemyEntity, "boss_status"):

    def _default_boss_status(self: EnemyEntity) -> tuple[int, int, bool] | None:
        return None

    EnemyEntity.boss_status = _default_boss_status  # type: ignore[attr-defined]


from source.core.entities.boss import BowserEntity  # noqa: E402


def _bowser_on_bridge_collapse(self: BowserEntity, session: GameSession) -> int:
    return self.drop_into_lava(session)


def _bowser_boss_status(self: BowserEntity) -> tuple[int, int, bool] | None:
    return (self.hp, self.max_hp, self.is_enraged)


BowserEntity.on_bridge_collapse = _bowser_on_bridge_collapse  # type: ignore[method-assign]
BowserEntity.boss_status = _bowser_boss_status  # type: ignore[method-assign]


class GameSession:
    """Framework-agnostic fixed-timestep game simulation orchestrator."""

    def __init__(
        self,
        input_provider: IInputProvider,
        save_storage: ISaveStorage,
        level_loader: ILevelLoader,
        audio_service: IAudioService,
        observers: list[IHudObserver] | None = None,
    ) -> None:
        self.input_provider = input_provider
        self.save_storage = save_storage
        self.level_loader = level_loader
        self.audio = audio_service
        self._observers: list[IHudObserver] = list(observers or [])

        self.balance: BalanceConfig = self.level_loader.load_balance()
        self.collision_solver = CollisionSolver()
        self.rule_engine = MarioRuleEngine()

        self.level: LevelData = self.level_loader.load_level("level_1")
        self.mode_id: str = "campaign"
        self.boss_rush_stage: int = 0
        self.state: GameState = GameState.PLAYING

        self.player: PlayerEntity = self._build_player(
            Vector2D(self.level.spawn_x, self.level.spawn_y)
        )
        self._active_spawn: Vector2D = Vector2D(self.level.spawn_x, self.level.spawn_y)
        self.camera: CameraWindow = CameraWindow()

        self._enemies: list[EnemyEntity] = []
        self._items: list[ItemEntity] = []
        self._projectiles: list[ProjectileEntity] = []
        self._fire_sticks: list[FireStick] = []
        self._remaining_time: float = self.level.time_limit
        self.elapsed_time: float = 0.0
        self.enemies_defeated: int = 0
        self.combo_multiplier: int = 1
        self._frame_events: list[str] = []
        self._respawn_delay: float = 0.0
        self.victory_reason: str = ""
        self._level_start_score: int = 0
        self.player_label: str = "GUEST"

        self._populate_level_entities()

    # --- Observer Management ---

    @property
    def observer_count(self) -> int:
        return len(self._observers)

    def subscribe(self, observer: IHudObserver) -> None:
        if observer not in self._observers:
            self._observers.append(observer)

    def unsubscribe(self, observer: IHudObserver) -> None:
        self._observers = [obs for obs in self._observers if obs is not observer]

    def clear_observers(self) -> None:
        self._observers.clear()

    def emit_event(self, event_type: str, payload: dict[str, Any]) -> None:
        self._frame_events.append(event_type)
        if event_type == "camera_shake":
            self.camera.trigger_shake(
                duration=float(payload.get("duration", 0.35)),
                intensity=float(payload.get("intensity", 6.0)),
            )
        for obs in tuple(self._observers):
            obs.on_event(event_type, payload)

    # --- Encapsulated Immutable Collections & Invariants ---

    @property
    def enemies(self) -> tuple[EnemyEntity, ...]:
        return tuple(self._enemies)

    @property
    def items(self) -> tuple[ItemEntity, ...]:
        return tuple(self._items)

    @property
    def projectiles(self) -> tuple[ProjectileEntity, ...]:
        return tuple(self._projectiles)

    @property
    def fire_sticks(self) -> tuple[FireStick, ...]:
        return tuple(self._fire_sticks)

    @property
    def remaining_time(self) -> float:
        return self._remaining_time

    @remaining_time.setter
    def remaining_time(self, value: float) -> None:
        self._remaining_time = max(0.0, float(value))

    @property
    def level_score(self) -> int:
        """Points earned within the current level (excluding carried-over campaign score)."""
        return max(0, self.player.score - self._level_start_score)

    # --- Level Setup & Reset ---

    def _build_player(self, spawn: Vector2D) -> PlayerEntity:
        b = self.balance
        return PlayerEntity(
            position=spawn,
            lives=3,
            coins=0,
            score=0,
            walk_speed=b.player_walk_speed,
            run_speed=b.player_run_speed,
            accel=b.player_accel,
            friction=b.player_friction,
            jump_velocity=b.player_jump_velocity,
            stomp_bounce=b.player_stomp_bounce,
            gravity=b.gravity,
            max_fall_speed=b.max_fall_speed,
            default_invincible_duration=b.invincible_duration,
            star_duration=b.star_duration,
        )

    def start_level(
        self,
        level_id: str,
        mode_id: str = "campaign",
        boss_rush_stage: int = 0,
        preserve_player_stats: bool = False,
    ) -> None:
        self.balance = self.level_loader.load_balance()
        self.level = self.level_loader.load_level(level_id)
        self.mode_id = mode_id
        self.boss_rush_stage = boss_rush_stage
        self.state = GameState.PLAYING
        self.victory_reason = ""
        self._respawn_delay = 0.0
        self.elapsed_time = 0.0
        self.combo_multiplier = 1

        modes = {m.mode_id: m for m in self.level_loader.load_modes()}
        mode_cfg = modes.get(mode_id)
        if mode_cfg is not None and mode_cfg.time_limit_override is not None:
            self._remaining_time = mode_cfg.time_limit_override
        else:
            self._remaining_time = self.level.time_limit

        spawn = Vector2D(self.level.spawn_x, self.level.spawn_y)
        self._active_spawn = spawn
        if preserve_player_stats:
            self.player.reset_for_respawn(spawn, keep_form=True)
            self._level_start_score = self.player.score
        else:
            self.player = self._build_player(spawn)
            self.enemies_defeated = 0
            self._level_start_score = 0

        self.camera = CameraWindow()
        self.camera.update(self.player.position.x, self.level.tile_map.pixel_width, 0.0)
        self._populate_level_entities()
        self.audio.play_bgm(self.level.bgm)
        self._notify_hud()

    def _populate_level_entities(self) -> None:
        self._enemies.clear()
        self._items.clear()
        self._projectiles.clear()
        self._fire_sticks.clear()

        for sp in self.level.enemy_spawns:
            kwargs: dict[str, Any] = {"facing": Direction(sp.facing)}
            if sp.enemy_type == "bowser":
                stage_bonus = self.boss_rush_stage
                base_hp = sp.hp if sp.hp is not None else self.balance.bowser_hp
                enrage_ratio = (
                    sp.enrage_ratio
                    if sp.enrage_ratio is not None
                    else self.balance.bowser_enrage_ratio
                )
                kwargs["hp"] = base_hp + stage_bonus
                kwargs["enrage_ratio"] = enrage_ratio
                kwargs["speed_scale"] = 1.0 + 0.15 * stage_bonus
            elif sp.timer_offset > 0.0:
                kwargs["timer_offset"] = sp.timer_offset
            enemy = create_enemy(sp.enemy_type, Vector2D(sp.x, sp.y), **kwargs)
            self._enemies.append(enemy)

        for isp in self.level.item_spawns:
            self._items.append(create_item(isp.item_type, Vector2D(isp.x, isp.y)))

        for fs in self.level.fire_sticks:
            self._fire_sticks.append(
                FireStick(
                    pivot_x=fs.pivot_x,
                    pivot_y=fs.pivot_y,
                    num_balls=fs.num_balls,
                    spacing=fs.spacing,
                    angular_speed=fs.angular_speed,
                )
            )

    def spawn_enemy(self, enemy: EnemyEntity) -> None:
        self._enemies.append(enemy)

    def spawn_item(self, item: ItemEntity) -> None:
        self._items.append(item)

    def spawn_projectile(self, projectile: ProjectileEntity) -> None:
        self._projectiles.append(projectile)

    def award_combo_points(self, base_points: int, multiplier: int = 1) -> int:
        self.player.combo_count += 1
        self.enemies_defeated += 1
        total_mult = max(1, multiplier * min(4, self.player.combo_count))
        self.combo_multiplier = total_mult
        pts = base_points * total_mult
        self.emit_event(
            "score_popup",
            {
                "x": self.player.position.x,
                "y": self.player.position.y - 12.0,
                "score": pts,
            },
        )
        return pts

    def activate_checkpoint(self, checkpoint: Checkpoint) -> None:
        idx = self.level.checkpoints.index(checkpoint)
        self.level.checkpoints[idx] = Checkpoint(
            checkpoint.x, checkpoint.y, reached=True
        )
        self._active_spawn = Vector2D(checkpoint.x, checkpoint.y)
        self.emit_event("checkpoint_reached", {"x": checkpoint.x, "y": checkpoint.y})

    def trigger_victory(self, reason: str = "flagpole") -> None:
        if self.state == GameState.WON:
            return
        self.victory_reason = reason
        # Time bonus
        time_bonus = int(self._remaining_time) * 10
        self.player.add_score(time_bonus)
        self.state = GameState.WON
        self.audio.play_sfx("powerup")
        self.emit_event("victory", {"reason": reason, "score": self.player.score})

    def toggle_pause(self) -> None:
        if self.state == GameState.PLAYING:
            self.state = GameState.PAUSED
        elif self.state == GameState.PAUSED:
            self.state = GameState.PLAYING

    # --- Fixed-Step Simulation Tick ---

    def tick(self, dt: float) -> None:
        """Advance simulation by dt seconds."""
        if dt <= 0.0:
            return
        self._frame_events.clear()
        inp = self.input_provider.get_input()

        if inp.pause_pressed and self.state in (GameState.PLAYING, GameState.PAUSED):
            self.toggle_pause()
            self._notify_hud()
            return

        if self.state != GameState.PLAYING:
            self._notify_hud()
            return

        # Countdown clock
        self.elapsed_time += dt
        self.remaining_time = self._remaining_time - dt
        if self._remaining_time <= 0.0:
            self.player.kill_instantly()
            self.state = GameState.TIME_OUT
            self.audio.play_sfx("powerdown")
            self._notify_hud()
            return

        # Handle dead Mario respawn / GameOver transition
        if self.player.is_dead:
            self._tick_dead_player(dt)
            self._notify_hud()
            return

        # Moving platforms & FireSticks
        for plat in self.level.moving_platforms:
            plat.update(dt)
        for stick in self._fire_sticks:
            stick.update(dt)

        # Player input, projectile firing, gravity, swept collision
        self._tick_player(inp, dt)

        # Enemies
        self._tick_enemies(dt)

        # Items
        self._tick_items(dt)

        # Projectiles
        self._tick_projectiles(dt)

        # Entity-vs-Entity & Hazards
        self._resolve_interactions(inp, dt)

        # Cleanup inactive/offscreen entities
        self._cleanup_entities()

        # Check if Bowser was defeated by HP == 0
        if self.level.is_boss_level:
            boss_alive = any(
                e.active and e.boss_status() is not None and e.hp > 0
                for e in self._enemies
            )
            if not boss_alive and self.state == GameState.PLAYING:
                self.trigger_victory("boss_defeated")

        # Update camera
        self.camera.update(self.player.position.x, self.level.tile_map.pixel_width, dt)

        # Flush player-requested SFX
        for sfx in self.player.consume_sfx():
            self.audio.play_sfx(sfx)

        self._notify_hud()

    def _tick_dead_player(self, dt: float) -> None:
        self.player.velocity = Vector2D(
            0.0,
            min(
                self.balance.max_fall_speed,
                self.player.velocity.y + self.balance.gravity * dt,
            ),
        )
        self.player.position = self.player.position + self.player.velocity * dt
        self._respawn_delay += dt
        if self._respawn_delay >= 1.2:
            self._respawn_delay = 0.0
            if self.player.lives <= 0:
                self.state = GameState.GAME_OVER
            else:
                self.player.reset_for_respawn(self._active_spawn, keep_form=False)
                self.camera.update(
                    self.player.position.x, self.level.tile_map.pixel_width, 0.0
                )

    def _tick_player(self, inp: InputState, dt: float) -> None:
        self.player.handle_input(inp, dt)
        self.player.update(dt)

        # Shoot FireBall / IceBall if action pressed
        if inp.action_pressed and self.player.can_shoot_projectile():
            proj_kind = self.player.state.projectile_kind()
            spawn_x = (
                self.player.aabb.right + 2.0
                if self.player.facing == Direction.RIGHT
                else self.player.aabb.left - 14.0
            )
            spawn_pos = Vector2D(spawn_x, self.player.aabb.center_y - 6.0)
            if proj_kind == "fireball":
                self.spawn_projectile(
                    FireBall(
                        spawn_pos, self.player.facing, speed=self.balance.fireball_speed
                    )
                )
                self.player.shoot_cooldown = 0.25
                self.player.request_sfx("fireball")
            elif proj_kind == "iceball":
                self.spawn_projectile(
                    IceBall(
                        spawn_pos, self.player.facing, speed=self.balance.iceball_speed
                    )
                )
                self.player.shoot_cooldown = 0.28
                self.player.request_sfx("fireball")

        # Responsive platforming gravity (apex hang, fast-fall, short-hop decay)
        self.player.apply_gravity(dt, inp.jump_held)

        col = self.collision_solver.move_and_collide(
            self.player, self.level.tile_map, self.level.moving_platforms, dt
        )
        self.player.on_ground = col.on_ground
        if col.on_ground:
            self.player.coyote_timer = 0.10
        if col.hit_ceiling and col.hit_tiles_top:
            ts = self.level.tile_map.tile_size
            px = self.player.aabb.center_x
            best_tx, best_ty = min(
                col.hit_tiles_top,
                key=lambda coord: abs((coord[0] + 0.5) * ts - px),
            )
            self.rule_engine.resolve_block_bump(self.player, best_tx, best_ty, self)

    def _tick_enemies(self, dt: float) -> None:
        for enemy in self._enemies:
            if not enemy.active:
                continue
            if not self.camera.is_active(enemy.aabb) and enemy.boss_status() is None:
                continue
            enemy.update(dt)
            if not enemy.active or enemy.state in (EnemyState.DYING, EnemyState.DEAD):
                continue

            enemy.think(self.player, self.level, dt)
            if hasattr(enemy, "has_shockwave_event") and enemy.has_shockwave_event():
                self.emit_event("camera_shake", {"duration": 0.2, "intensity": 4.0})

            for proj in enemy.consume_pending_projectiles(self.player):
                self.spawn_projectile(proj)

            if enemy.has_gravity:
                vy = min(
                    self.balance.max_fall_speed,
                    enemy.velocity.y + self.balance.gravity * dt,
                )
                enemy.velocity = enemy.velocity.with_y(vy)

            col = self.collision_solver.move_and_collide(
                enemy,
                self.level.tile_map,
                self.level.moving_platforms,
                dt,
                solid_tiles=enemy.has_gravity,
            )
            enemy.on_ground = col.on_ground
            if col.hit_x:
                enemy.on_wall_hit()

    def _tick_items(self, dt: float) -> None:
        for item in self._items:
            if not item.active:
                continue
            item.update(dt)
            if item.has_gravity:
                vy = min(
                    self.balance.max_fall_speed,
                    item.velocity.y + self.balance.gravity * dt,
                )
                item.velocity = item.velocity.with_y(vy)
            col = self.collision_solver.move_and_collide(
                item,
                self.level.tile_map,
                self.level.moving_platforms,
                dt,
                solid_tiles=item.has_gravity,
            )
            item.on_ground = col.on_ground
            if col.hit_x:
                item.on_wall_hit()
            if col.on_ground:
                item.on_floor_hit()

    def _tick_projectiles(self, dt: float) -> None:
        for proj in self._projectiles:
            if not proj.active:
                continue
            proj.update(dt)
            if not proj.active:
                continue
            if proj.gravity_scale != 0.0:
                vy = min(
                    self.balance.max_fall_speed,
                    proj.velocity.y + self.balance.gravity * proj.gravity_scale * dt,
                )
                proj.velocity = proj.velocity.with_y(vy)
            col = self.collision_solver.move_and_collide(
                proj,
                self.level.tile_map,
                self.level.moving_platforms,
                dt,
                solid_tiles=True,
            )
            if col.hit_x:
                proj.on_hit_wall()
            if col.on_ground:
                proj.on_hit_floor()
            if col.hit_ceiling:
                proj.on_hit_ceiling()

    def _resolve_interactions(self, inp: InputState, dt: float) -> None:
        # Player vs Enemies
        for enemy in self._enemies:
            self.rule_engine.resolve_player_enemy_collision(
                self.player, enemy, self, dt
            )

        # Enemy vs Enemy (sliding shells / ice blocks)
        n_enemies = len(self._enemies)
        for i in range(n_enemies):
            for j in range(i + 1, n_enemies):
                self.rule_engine.resolve_enemy_enemy_collision(
                    self._enemies[i], self._enemies[j], self
                )

        # Projectiles vs Enemies & Player & Projectiles
        n_proj = len(self._projectiles)
        for i in range(n_proj):
            for j in range(i + 1, n_proj):
                self.rule_engine.resolve_projectile_projectile_collision(
                    self._projectiles[i], self._projectiles[j], self
                )

        for proj in self._projectiles:
            for enemy in self._enemies:
                self.rule_engine.resolve_projectile_enemy_collision(proj, enemy, self)
            self.rule_engine.resolve_projectile_player_collision(
                proj, self.player, self
            )

        # Player vs Items
        for item in self._items:
            self.rule_engine.resolve_player_item_collision(self.player, item, self)

        # Level hazards & win triggers
        self.rule_engine.resolve_level_hazards_and_goals(
            self.player, self._fire_sticks, inp, self
        )

    def _cleanup_entities(self) -> None:
        h = self.level.tile_map.pixel_height
        self._enemies = [
            e for e in self._enemies if e.active and e.position.y <= h + 128.0
        ]
        self._items = [
            it for it in self._items if it.active and it.position.y <= h + 128.0
        ]
        self._projectiles = [
            p
            for p in self._projectiles
            if p.active and not self.camera.is_offscreen_despawn(p.aabb, h)
        ]

    # --- Save / Load Persistence ---

    def to_save_game(self) -> SaveGame:
        return SaveGame(
            schema_version=SAVE_SCHEMA_VERSION,
            level_id=self.level.level_id,
            mode_id=self.mode_id,
            score=self.player.score,
            coins=self.player.coins,
            lives=self.player.lives,
            time_left=self._remaining_time,
            camera_x=self.camera.x,
            player=self.player.to_snapshot(),
            enemies=[e.to_snapshot() for e in self._enemies if e.active],
            triggered_blocks=sorted(self.level.tile_map.triggered_blocks),
            boss_rush_stage=self.boss_rush_stage,
            level_start_score=self._level_start_score,
        )

    def load_from_save(self, save_game: SaveGame) -> None:
        save_game.validate()
        self.start_level(
            level_id=save_game.level_id,
            mode_id=save_game.mode_id,
            boss_rush_stage=save_game.boss_rush_stage,
        )
        self.player.score = save_game.score
        self._level_start_score = min(save_game.score, save_game.level_start_score)
        # Restore exact coins and lives without rollover interference
        self.player._coins = save_game.coins
        self.player._lives = save_game.lives
        self.player.restore_from_snapshot(save_game.player)
        self.remaining_time = save_game.time_left
        self.camera.x = save_game.camera_x

        for coord in save_game.triggered_blocks:
            self.level.tile_map.mark_triggered(coord)

        self._enemies.clear()
        for snap in save_game.enemies:
            enemy = create_enemy(
                snap.enemy_type,
                Vector2D(snap.x, snap.y),
                facing=Direction(snap.facing),
            )
            enemy.restore_from_snapshot(snap)
            self._enemies.append(enemy)

        self._notify_hud()

    def save_to_slot(self, slot: int = 1) -> None:
        self.save_storage.save(slot, self.to_save_game())

    def load_from_slot(self, slot: int = 1) -> None:
        save_game = self.save_storage.load(slot)
        self.load_from_save(save_game)

    # --- HUD Notification ---

    def _notify_hud(self) -> None:
        boss_hp: int | None = None
        boss_max_hp: int | None = None
        boss_enraged = False
        for enemy in self._enemies:
            status = enemy.boss_status()
            if status is not None and enemy.active:
                boss_hp, boss_max_hp, boss_enraged = status
                break

        snapshot = HudSnapshot(
            score=self.player.score,
            coins=self.player.coins,
            lives=self.player.lives,
            time_left=self._remaining_time,
            level_id=self.level.level_id,
            mode_id=self.mode_id,
            player_form=self.player.form.value,
            game_state=self.state.value,
            boss_hp=boss_hp,
            boss_max_hp=boss_max_hp,
            boss_enraged=boss_enraged,
            combo_multiplier=self.combo_multiplier,
            events=tuple(self._frame_events),
            player_name=self.player_label,
        )
        for obs in tuple(self._observers):
            obs.on_hud_updated(snapshot)
