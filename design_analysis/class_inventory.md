# Bảng Kiểm Kê Đầy Đủ Các Class, Interface/ABC, Enum & Module Thực Thể

Tài liệu này thống kê toàn bộ các lớp (`class`), lớp trừu tượng (`ABC`), `dataclass`, `Enum`/`StrEnum`, hàm Factory cấp module, và Test Doubles có trong dự án **Super Mario Bros.** (Python 3.12 + Pygame 2.6). Mọi tên lớp, đường dẫn, thuộc tính và phương thức đều được kiểm tra trực tiếp từ mã nguồn.

---

## Tổng Quan Thống Kê
- **Tầng Core (`source/core/`):** 44 class/ABC/dataclass/enum + nhóm hàm Registry Factory (`registry.py`) & toán học (`swept_intersects`).
- **Tầng Infra (`source/infra/`):** 6 class/dataclass (3 Repository/Storage/Loader + 2 Settings/HighScore DTO + hằng số đường dẫn).
- **Tầng App (`source/app/`):** 19 class/ABC/dataclass (Composition Root, Adapters, Object Pool + Particle DTOs, 1 UI Context + 1 Abstract UI State + 8 Concrete UI States, 5 View Renderers).
- **Tổng số lớp sản phẩm (`source/`):** **69 class / interface / enum / dataclass** (chưa tính 4 Test Doubles trong `tests/conftest.py`).

---

## 1. Tầng Domain Core (`source/core/`)

### 1.1. Toán học & Ngoại lệ (`math2d.py`, `exceptions.py`)
| Tên | Loại | File | Thuộc tính / Phương thức chính | Quan hệ |
| :--- | :--- | :--- | :--- | :--- |
| `Vector2D` | `@dataclass(frozen=True, slots=True)` | `source/core/math2d.py` | `x: float`, `y: float`; `__add__`, `__sub__`, `__mul__`, `length()`, `normalized()`, `dot()`, `with_x()`, `with_y()` | Value Object bất biến |
| `AABB` | `@dataclass(frozen=True, slots=True)` | `source/core/math2d.py` | `x`, `y`, `width`, `height`; `left`, `right`, `top`, `bottom`, `center_x`, `center_y`, `intersects()`, `touches_or_intersects()`, `translated()`, `expanded()` | Value Object bất biến; hàm `swept_intersects()` hỗ trợ |
| `MarioGameError` | `Exception` (Base) | `source/core/exceptions.py` | Lớp gốc cho toàn bộ ngoại lệ miền | Kế thừa `Exception` |
| `InvalidLevelDataError` | `Exception` | `source/core/exceptions.py` | Lỗi JSON màn chơi / balance / modes | Kế thừa `MarioGameError` |
| `SaveCorruptedError` | `Exception` | `source/core/exceptions.py` | Lỗi file save hỏng / thiếu trường / slot không hợp lệ | Kế thừa `MarioGameError` |
| `SaveVersionMismatchError` | `Exception` | `source/core/exceptions.py` | Sai `schema_version` khi đọc save | Kế thừa `MarioGameError` |
| `EntityRegistryError` | `Exception` | `source/core/exceptions.py` | Lỗi trùng khóa hoặc khóa không tồn tại trong registry | Kế thừa `MarioGameError` |
| `AudioAssetError` | `Exception` | `source/core/exceptions.py` | Lỗi kiểm tra tài nguyên âm thanh | Kế thừa `MarioGameError` |
| `DomainInvariantError` | `Exception` | `source/core/exceptions.py` | Lỗi vi phạm bất biến (nâng cấp trái quy tắc, âm xu/mạng...) | Kế thừa `MarioGameError` |

### 1.2. Các Cổng Giao Tiếp & DTO (`ports.py`)
| Tên | Loại | File | Thuộc tính / Phương thức chính | Quan hệ |
| :--- | :--- | :--- | :--- | :--- |
| `InputState` | `@dataclass(frozen=True)` | `source/core/ports.py` | `left`, `right`, `up`, `down`, `jump_held`, `jump_pressed`, `run_held`, `action_pressed`, `pause_pressed` | DTO đầu vào mỗi tick |
| `HudSnapshot` | `@dataclass(frozen=True)` | `source/core/ports.py` | `score`, `coins`, `lives`, `time_left`, `level_id`, `mode_id`, `player_form`, `game_state`, `boss_hp`, `boss_max_hp`, `boss_enraged`, `combo_multiplier`, `events` | DTO đẩy cho `IHudObserver` |
| `IInputProvider` | `ABC` (Port) | `source/core/ports.py` | `@abstractmethod get_input() -> InputState` | Được `PygameInputProvider`, `StubInputProvider` thực thi |
| `ISaveStorage` | `ABC` (Port) | `source/core/ports.py` | `@abstractmethod save()`, `load()`, `exists()`, `delete()` | Được `JsonSaveStorage`, `FakeSaveStorage` thực thi |
| `IHudObserver` | `ABC` (Port / GoF Observer) | `source/core/ports.py` | `@abstractmethod on_hud_updated(snapshot)`, `on_event(event_type, payload)` | Được `HudView`, `SpyHudObserver` thực thi |
| `IAudioService` | `ABC` (Port) | `source/core/ports.py` | `@abstractmethod play_bgm()`, `stop_bgm()`, `play_sfx()`, `set_music_volume()`, `set_sfx_volume()` | Được `PygameAudioService`, `StubAudioService` thực thi |
| `ILevelLoader` | `ABC` (Port) | `source/core/ports.py` | `@abstractmethod load_level()`, `list_levels()`, `load_balance()`, `load_modes()` | Được `JsonLevelLoader` thực thi |

### 1.3. Cấu Trúc Màn Chơi & Save (`level.py`, `save.py`)
| Tên | Loại | File | Thuộc tính / Phương thức chính | Quan hệ |
| :--- | :--- | :--- | :--- | :--- |
| `TileType` | `StrEnum` | `source/core/level.py` | 14 ký hiệu ô gạch (`EMPTY`, `GROUND`, `BRICK`, `QUESTION`, `HARD_BLOCK`, `PIPE_*`, `LAVA`, `BRIDGE`, `FLAGPOLE`, `AXE`, `USED_BLOCK`), `@property is_solid` | Dùng trong `TileMap` |
| `BalanceConfig` | `@dataclass(frozen=True)` | `source/core/level.py` | `tile_size`, `gravity`, `max_fall_speed`, `player_*`, `bowser_*`, `scores: dict[str, int]` | Tải từ `balance.json` |
| `ModeConfig` | `@dataclass(frozen=True)` | `source/core/level.py` | `mode_id`, `name`, `description`, `level_ids`, `time_limit_override`, `medal_thresholds`, `boss_rush_stages` | Tải từ `modes.json` |
| `LevelSummary` | `@dataclass(frozen=True)` | `source/core/level.py` | `level_id`, `name`, `theme`, `time_limit`, `is_boss_level` | Hiển thị trên `LevelSelectState` |
| `EnemySpawn` | `@dataclass(frozen=True)` | `source/core/level.py` | `enemy_type`, `x`, `y`, `facing`, `patrol_range`, `hp`, `enrage_ratio`, `timer_offset` | Thành phần của `LevelData` |
| `ItemSpawn` | `@dataclass(frozen=True)` | `source/core/level.py` | `item_type`, `x`, `y` | Thành phần của `LevelData` |
| `FireStickSpawn` | `@dataclass(frozen=True)` | `source/core/level.py` | `pivot_x`, `pivot_y`, `num_balls`, `spacing`, `angular_speed` | Thành phần của `LevelData` |
| `Checkpoint` | `@dataclass(frozen=True)` | `source/core/level.py` | `x`, `y`, `reached` | Thành phần của `LevelData` |
| `WarpZone` | `@dataclass(frozen=True)` | `source/core/level.py` | `entry_x`, `entry_y`, `dest_x`, `dest_y`, `requires_down` | Thành phần của `LevelData` |
| `MovingPlatform` | `@dataclass(slots=True)` | `source/core/level.py` | `x`, `y`, `width`, `height`, `dx`, `dy`, `range_px`, `speed`, `delta_x`, `delta_y`; `aabb`, `update(dt)` | Thành phần của `LevelData` |
| `TileMap` | `class` | `source/core/level.py` | `grid`, `tile_size`, `block_contents`, `triggered_blocks`, `bridge_collapsed`; `get_tile()`, `set_tile()`, `is_solid()`, `get_solid_rects_in_region()`, `trigger_block()`, `mark_triggered()`, `collapse_bridge()` | Thành phần của `LevelData` |
| `LevelData` | `@dataclass(slots=True)` | `source/core/level.py` | `level_id`, `name`, `theme`, `bgm`, `tile_map`, `time_limit`, `spawn_x`, `spawn_y`, `flagpole_x`, `axe_aabb`, `is_boss_level`, danh sách spawn/platform/checkpoint/warp | Sở hữu bởi `GameSession` |
| `CameraWindow` | `@dataclass(slots=True)` | `source/core/level.py` | `x`, `y`, `viewport_w=800`, `viewport_h=480`, `shake_timer`, `shake_intensity`; `update()`, `trigger_shake()`, `is_active()`, `is_offscreen_despawn()` | Sở hữu bởi `GameSession` |
| `PlayerSnapshot` | `@dataclass(frozen=True)` | `source/core/save.py` | `x`, `y`, `vx`, `vy`, `form`, `facing`, `invincible_timer`, `star_timer`; `to_dict()`, `from_dict()` | Thành phần của `SaveGame` |
| `EnemySnapshot` | `@dataclass(frozen=True)` | `source/core/save.py` | `enemy_type`, `x`, `y`, `vx`, `vy`, `state`, `hp`, `frozen_timer`, `freeze_count`, `facing`; `to_dict()`, `from_dict()` | Thành phần của `SaveGame` |
| `SaveGame` | `@dataclass(frozen=True)` | `source/core/save.py` | `schema_version`, `level_id`, `mode_id`, `score`, `coins`, `lives`, `time_left`, `camera_x`, `player`, `enemies`, `triggered_blocks`, `boss_rush_stage`; `validate()`, `to_dict()`, `from_dict()` | Schema chính của `save_slot_*.json` |

### 1.4. Thực Thể Cơ Sở, Nhân Vật & Trạng Thái (`entities/base.py`, `player.py`, `player_state.py`, `registry.py`)
| Tên | Loại | File | Thuộc tính / Phương thức chính | Quan hệ |
| :--- | :--- | :--- | :--- | :--- |
| `GameState` | `StrEnum` | `source/core/entities/base.py` | `MENU`, `PLAYING`, `PAUSED`, `WON`, `GAME_OVER`, `TIME_OUT` | Trạng thái của `GameSession` |
| `PlayerForm` | `StrEnum` | `source/core/entities/base.py` | `SMALL`, `BIG`, `FIRE`, `ICE` | Hình dạng của `PlayerEntity` |
| `EnemyState` | `StrEnum` | `source/core/entities/base.py` | `PATROL`, `SHELL_IDLE`, `SHELL_SLIDING`, `FROZEN`, `DYING`, `DEAD` | Trạng thái của `EnemyEntity` |
| `Direction` | `Enum(int)` | `source/core/entities/base.py` | `LEFT = -1`, `RIGHT = 1` | Hướng quay mặt |
| `Entity` | `ABC` | `source/core/entities/base.py` | `entity_id`, `position: Vector2D`, `velocity: Vector2D`, `width`, `height`, `facing`, `active`; `@property aabb`, `@abstractmethod update(dt)` | Lớp gốc mọi thực thể không gian |
| `CharacterEntity` | `ABC` | `source/core/entities/base.py` | `hp`, `max_hp`, `on_ground`; `take_damage(amount)` | Kế thừa `Entity` |
| `PlayerEntity` | `class` (Context) | `source/core/entities/player.py` | `_state: PlayerState`, `_lives`, `_coins`, `score`, `invincible_timer`, `shoot_cooldown`, `coyote_timer`, `jump_buffer_timer`, `combo_count`; `add_life()`, `lose_life()`, `collect_coin()`, `upgrade_to()`, `apply_star_invincibility()`, `restore_state()`, `effective_gravity()`, `apply_gravity()`, `handle_input()`, `update()`, `take_hit()`, `kill_instantly()`, `to_snapshot()`, `restore_from_snapshot()` | Kế thừa `CharacterEntity`; sở hữu `PlayerState` |
| `PlayerState` | `ABC` (State) | `source/core/entities/player_state.py` | `@abstractmethod form`, `height`, `is_dead`, `is_star_invincible`, `projectile_kind()`, `can_shoot_projectile()`, `can_collect_items()`, `can_break_bricks()`, `can_transition_to()`, `handle_input()`, `update()`, `@abstractmethod on_damage()` | Lớp trừu tượng GoF State |
| `SmallMarioState` | `class` | `player_state.py` | `form -> SMALL`, `on_damage() -> DeadState()` | Kế thừa `PlayerState` |
| `SuperMarioState` | `class` | `player_state.py` | `form -> BIG`, `on_damage() -> SmallMarioState()` | Kế thừa `PlayerState` |
| `FireMarioState` | `class` | `player_state.py` | `form -> FIRE`, `can_shoot_projectile() -> True`, `projectile_kind() -> "fireball"`, `on_damage() -> SuperMarioState()` | Kế thừa `PlayerState` |
| `IceMarioState` | `class` | `player_state.py` | `form -> ICE`, `can_shoot_projectile() -> True`, `projectile_kind() -> "iceball"`, `on_damage() -> SuperMarioState()` | Kế thừa `PlayerState` |
| `StarInvincibleState` | `class` | `player_state.py` | `previous_state: PlayerState`, `timer`; bọc & ủy quyền về `previous_state`, tự `restore_state()` khi hết giờ | Kế thừa `PlayerState` & giữ `previous_state` |
| `DeadState` | `class` | `player_state.py` | `is_dead = True`, khóa điều khiển/nhặt đồ/phá gạch | Kế thừa `PlayerState` |
| *(Module Registry)* | Functions + Dicts | `source/core/entities/registry.py` | `_ENEMY_REGISTRY`, `_ITEM_REGISTRY`, `register_enemy()`, `register_item()`, `create_enemy()`, `create_item()`, `list_registered_enemies()`, `list_registered_items()` | GoF Factory / Registry |

### 1.5. Kẻ Địch, Boss, Vật Phẩm, Đạn & AI (`enemy.py`, `boss.py`, `items.py`, `projectiles.py`, `ai/strategies.py`)
| Tên | Loại | File | Thuộc tính / Phương thức chính | Quan hệ |
| :--- | :--- | :--- | :--- | :--- |
| `IAIStrategy` | `ABC` (Strategy) | `source/core/ai/strategies.py` | `@abstractmethod think(enemy, player, level, dt)` | Giao diện GoF Strategy cho AI |
| `PatrolStrategy` | `class` | `ai/strategies.py` | `speed`, `avoid_ledges`; tuần tra ngang, tránh mép vực | Thực thi `IAIStrategy` |
| `AmbushStrategy` | `class` | `ai/strategies.py` | `emerge_height`, `cycle_speed`, `safe_distance`, `pause_duration`; trồi/thụt khỏi ống cống | Thực thi `IAIStrategy` |
| `ChaseStrategy` | `class` | `ai/strategies.py` | `speed`, `hover_amplitude`, `hover_frequency`, `fire_interval`; đuổi player / bay hình sin / bắn lửa | Thực thi `IAIStrategy` |
| `HammerBroStrategy` | `class` | `ai/strategies.py` | `speed`, `jump_interval`, `throw_interval`, `patrol_span`; nhảy tầng & ném búa | Thực thi `IAIStrategy` |
| `BossPhaseStrategy` | `class` | `ai/strategies.py` | `enrage_ratio`, `speed_scale`; `current_phase(hp, max_hp)` (3 phase), nhảy shockwave, bắn cầu lửa/barrage | Thực thi `IAIStrategy` |
| `EnemyEntity` | `class` (Base) | `source/core/entities/enemy.py` | `enemy_type`, `score_value`, `strategy: IAIStrategy`, `state: EnemyState`, `frozen_timer`, `freeze_count`; `think()`, `update()`, `can_be_stomped()`, `is_kickable()`, `on_stomp()`, `on_kick()`, `on_hit_by_fireball()`, `on_hit_by_ice()`, `on_hit_by_sliding_object()`, `on_star_touch()`, `to_snapshot()`, `restore_from_snapshot()` | Kế thừa `CharacterEntity`; sở hữu `IAIStrategy` |
| `Goomba` | `@register_enemy("goomba")` | `enemy.py` | `PatrolStrategy(72.0)`, `score=100` | Kế thừa `EnemyEntity` |
| `Koopa` | `@register_enemy("koopa")` | `enemy.py` | `shell_speed=340.0`, `PatrolStrategy(75.0, avoid_ledges=True)`, thu mai / đá mai | Kế thừa `EnemyEntity` |
| `FlyKoopa` | `@register_enemy("fly_koopa")` | `enemy.py` | `winged=True`, `ChaseStrategy(hover)`, giẫm lần 1 rụng cánh đổi sang `PatrolStrategy` | Kế thừa `Koopa` |
| `FireKoopa` | `@register_enemy("fire_koopa")` | `enemy.py` | `ChaseStrategy(55.0, fire_interval=2.4)` | Kế thừa `EnemyEntity` |
| `Piranha` | `@register_enemy("piranha")` | `enemy.py` | `AmbushStrategy`, `can_be_stomped()=False`, `hurts_player_on_top()=True` | Kế thừa `EnemyEntity` |
| `HammerBro` | `@register_enemy("hammer_bro")` | `enemy.py` | `HammerBroStrategy()`, `score=500` | Kế thừa `EnemyEntity` |
| `BowserEntity` | `@register_enemy("bowser")` | `source/core/entities/boss.py` | `hp=5`, `enrage_ratio=0.30`, `max_freezes=2`, `BossPhaseStrategy`; `phase`, `is_enraged`, `drop_into_lava()`, `_take_boss_damage()`, `consume_pending_projectiles()`, `has_shockwave_event()` | Kế thừa `EnemyEntity` |
| `ItemEffect` | `ABC` (Strategy) | `source/core/entities/items.py` | `@abstractmethod apply(player, session)` | Giao diện GoF Strategy cho Item |
| `MushroomEffect` | `class` | `items.py` | Nâng `SMALL -> BIG`, `+1000` điểm | Thực thi `ItemEffect` |
| `LifeMushroomEffect` | `class` | `items.py` | `+1` mạng, `+1000` điểm, popup `"1UP"` | Thực thi `ItemEffect` |
| `FireFlowerEffect` | `class` | `items.py` | `SMALL -> BIG` hoặc `BIG/ICE -> FIRE`, `+1000` điểm | Thực thi `ItemEffect` |
| `IceFlowerEffect` | `class` | `items.py` | `SMALL -> BIG` hoặc `BIG/FIRE -> ICE`, `+1000` điểm | Thực thi `ItemEffect` |
| `StarEffect` | `class` | `items.py` | Gọi `player.apply_star_invincibility()`, `+1000` điểm | Thực thi `ItemEffect` |
| `CoinEffect` | `class` | `items.py` | `collect_coin(1)` (100 xu -> 1UP), `+200` điểm | Thực thi `ItemEffect` |
| `ItemEntity` | `class` | `items.py` | `item_type`, `effect: ItemEffect`, `move_speed`, `has_gravity`, `bounces`; `update()`, `on_wall_hit()`, `on_floor_hit()` | Kế thừa `Entity`; sở hữu `ItemEffect` |
| `Mushroom`, `LifeMushroom`, `FireFlower`, `IceFlower`, `Star`, `CoinItem` | `@register_item(...)` | `items.py` | 6 lớp con tương ứng 6 loại vật phẩm, tự gắn `ItemEffect` tương ứng | Kế thừa `ItemEntity` |
| `ProjectileEntity` | `ABC` | `source/core/entities/projectiles.py` | `is_player_owned`, `gravity_scale`, `bounces_on_floor`, `lifetime`; `apply_to_enemy()`, `apply_to_player()`, `collide_with_projectile()` | Kế thừa `Entity` |
| `FireBall` | `class` | `projectiles.py` | Cầu lửa của Fire Mario, nảy sàn, gọi `enemy.on_hit_by_fireball()` | Kế thừa `ProjectileEntity` |
| `IceBall` | `class` | `projectiles.py` | Cầu băng của Ice Mario, gọi `enemy.on_hit_by_ice()` | Kế thừa `ProjectileEntity` |
| `SlidingIceBlock` | `class` | `projectiles.py` | Khối băng bị đá (`is_ice_block=True`), kích hoạt chuỗi `ice_shell_chain` | Kế thừa `ProjectileEntity` |
| `KoopaShell` | `class` | `projectiles.py` | Mai rùa trượt độc lập (`is_shell=True`), nảy tường | Kế thừa `ProjectileEntity` |
| `EnemyFireBall` | `class` | `projectiles.py` | Đạn lửa ngang của `FireKoopa` & `BowserEntity` | Kế thừa `ProjectileEntity` |
| `HammerProjectile` | `class` | `projectiles.py` | Búa bay parabol của `HammerBro`, xuyên tường/sàn | Kế thừa `ProjectileEntity` |
| `FireStick` | `class` | `projectiles.py` | Thanh cầu lửa xoay quanh trục `(pivot_x, pivot_y)`; `update()`, `get_ball_aabbs()`, `intersects_aabb()` | Bẫy lâu đài sở hữu bởi `GameSession` |

### 1.6. Quy Tắc, Va Chạm & Điều Phối Phiên (`rules/`)
| Tên | Loại | File | Thuộc tính / Phương thức chính | Quan hệ |
| :--- | :--- | :--- | :--- | :--- |
| `CollisionResult` | `@dataclass(slots=True)` | `source/core/rules/collision.py` | `hit_x`, `hit_y`, `hit_ceiling`, `on_ground`, `hit_tiles_top/bottom/side` | Kết quả từ `CollisionSolver` |
| `CollisionSolver` | `class` | `source/core/rules/collision.py` | `swept_overlap()`, `compute_substeps()`, `move_and_collide()` (sub-step tránh tunneling & moving platform) | Thành phần của `GameSession` |
| `MarioRuleEngine` | `class` | `source/core/rules/rule_engine.py` | `resolve_player_enemy_collision()`, `resolve_enemy_enemy_collision()`, `resolve_projectile_*()`, `resolve_player_item_collision()`, `resolve_block_bump()`, `resolve_level_hazards_and_goals()` | Thành phần của `GameSession` |
| `GameSession` | `class` (Subject & Facade) | `source/core/rules/session.py` | Quản lý vòng đời màn chơi, `tick(dt)`, `_observers`, `emit_event()`, `_notify_hud()`, `to_save_game()`, `load_from_save()`, `save_to_slot()`, `load_from_slot()` | Điều phối trung tâm tầng Core |

---

## 2. Tầng Hạ Tầng & Lưu Trữ JSON (`source/infra/`)

| Tên | Loại | File | Thuộc tính / Phương thức chính | Quan hệ |
| :--- | :--- | :--- | :--- | :--- |
| `JsonLevelLoader` | `class` (Adapter) | `source/infra/level_loader.py` | `load_balance()`, `load_modes()`, `list_levels()`, `load_level()`, `parse_level_dict()` | Thực thi `ILevelLoader` |
| `JsonSaveStorage` | `class` (Adapter) | `source/infra/json_save_storage.py` | `save()`, `load()`, `exists()`, `delete()`; ghi nguyên tử `.json.tmp -> os.replace()` | Thực thi `ISaveStorage` |
| `HighScoreEntry` | `@dataclass(frozen=True)` | `source/infra/highscore_repository.py` | `player_name`, `score`, `mode_id`, `level_id`, `clear_time`, `medal`, `enemies_defeated`, `recorded_at`; `from_dict()` | Bản ghi Top-10 trong `highscores.json` |
| `HighScoreRepository` | `class` | `source/infra/highscore_repository.py` | `MAX_ENTRIES_PER_MODE=10`; `get_top_scores()`, `record_score()` | Đọc/ghi nguyên tử `highscores.json` |
| `GameSettings` | `@dataclass(slots=True)` | `source/infra/settings_repository.py` | `musicVolume`, `sfxVolume`, `fullscreen`; `clamped()` | Cấu hình âm thanh & màn hình |
| `SettingsRepository` | `class` | `source/infra/settings_repository.py` | `load()`, `save()` | Đọc/ghi nguyên tử `settings.json` |

---

## 3. Tầng Ứng Dụng & Trình Bày Pygame (`source/app/`)

| Tên | Loại | File | Thuộc tính / Phương thức chính | Quan hệ |
| :--- | :--- | :--- | :--- | :--- |
| `GameApp` | `class` | `source/app/bootstrap.py` | `ctx: AppContext`, `clock: pygame.time.Clock`; `step(dt)`, `run_loop(max_frames)` | Khởi tạo bởi `create_app()`, gọi bởi `main.py` |
| `PygameInputProvider` | `class` (Adapter) | `source/app/pygame_input.py` | `notify_event(event)`, `get_input() -> InputState` | Thực thi `IInputProvider` |
| `PygameAudioService` | `class` (Adapter) | `source/app/audio.py` | `SFX_FILES` (6 SFX), `BGM_FILES` (4 BGM), silent dummy fallback; `play_bgm()`, `stop_bgm()`, `play_sfx()`, `set_music_volume()`, `set_sfx_volume()` | Thực thi `IAudioService` |
| `ScorePopUp`, `BrickPiece`, `FireBallEffect` | `@dataclass(slots=True)` | `source/app/pool.py` | Dữ liệu particle + `reset()` | Phần tử trong `GenericPool` |
| `GenericPool[T]` | `class` (Object Pool) | `source/app/pool.py` | `warm_up()`, `acquire()`, `release()`, `release_all()`, `active_items()` | Dùng bởi `HudView` |
| `SpriteLibrary` | `class` | `source/app/views/sprites.py` | Cắt & cache từ `mario_bros.png`, `smb_enemies_sheet.png`, `item_objects.png`, `tile_set.png`, `level_1_bg.png`, `title_screen.png` + `_swap_palette()` (Ice/Enrage) + procedural fallback | Dùng bởi Views & Screens |
| `LevelView` | `class` | `source/app/views/world_views.py` | `THEMES`, `render()` vẽ parallax cloud/hill/castle, tile động, cầu, cờ, rìu, lava, moving platform, checkpoint | Dùng `SpriteLibrary` |
| `PlayerView` | `class` | `world_views.py` | `render()` vẽ Mario theo form, hành động (`idle/walk/skid/jump/shoot/dead`), Star palette, lật hướng | Dùng `SpriteLibrary` |
| `EnemyView` | `class` | `world_views.py` | `render()` vẽ quái vật, mai rùa, lớp phủ đóng băng, Bowser enrage | Dùng `SpriteLibrary` |
| `BossHpBar` | `class` | `world_views.py` | `render(surface, snapshot: HudSnapshot)` | Thành phần của `HudView` |
| `HudView` | `class` (ConcreteObserver) | `world_views.py` | `attach(session)`, `detach()`, `on_hud_updated()`, `on_event()`, `update_particles()`, `reset_pools()`, `render()` | Thực thi `IHudObserver` |
| `AppContext` | `@dataclass(slots=True)` | `source/app/states/base.py` | Giữ `session`, `input_provider`, repositories, views, `screen`, `active_state`, caches; `show_toast()`, `try_save_slot()`, `try_load_slot()`, `set_state()` | Context của UI State Pattern |
| `UIScreenState` | `ABC` (UI State) | `source/app/states/base.py` | `on_enter()`, `on_exit()`, `@abstractmethod handle_event()`, `update()`, `render()` | Abstract State của UI |
| `TitleMenuState`, `LevelSelectState`, `PlayingState`, `PauseState`, `SettingsState`, `HighScoreState`, `GameOverState`, `VictoryState` | `class` (8 Concrete UI States) | `source/app/states/screens.py` | 8 màn hình đầy đủ của game (Menu chính, Chọn màn/mode, Chơi, Tạm dừng/Save/Load, Cài đặt, Bảng xếp hạng Top-10, Thua/Hết giờ, Chiến thắng + Huy chương & Boss Rush) | Kế thừa `UIScreenState` |

---

## 4. Test Doubles Trong Bộ Kiểm Thử (`tests/conftest.py`)

| Tên | Vai trò kiểm thử | Thực thi Port |
| :--- | :--- | :--- |
| `StubInputProvider` | Giả lập `InputState` cho test mô phỏng tất định | `IInputProvider` |
| `FakeSaveStorage` | Lưu `SaveGame` trên RAM không đụng ổ đĩa | `ISaveStorage` |
| `StubAudioService` | Ghi lại `bgm_history` & `sfx_history` | `IAudioService` |
| `SpyHudObserver` | Bắt giữ mọi `HudSnapshot` & `(event_type, payload)` từ `GameSession` | `IHudObserver` |
