# Phân Tích Kiến Trúc Hệ Thống & Luồng Dữ Liệu (Clean Architecture 3 Tầng)

Tài liệu này mô tả kiến trúc tổng thể của dự án **Super Mario Bros.** (Python 3.12 + Pygame 2.6), đối chiếu sơ đồ phụ thuộc gói, cơ chế cô lập tầng nghiệp vụ, hành vi động (dynamic behavior), và quy trình xử lý dữ liệu JSON.

---

## 1. Kiến Trúc 3 Tầng & Quy Tắc Phụ Thuộc (`app -> core <- infra`)

Hệ thống được tổ chức theo mô hình **Clean Architecture / Hexagonal (Ports & Adapters)** gồm 3 tầng độc lập về mặt hướng phụ thuộc:

```text
                       main.py (Entry Point)
                                 |
                                 v
                  source/app/bootstrap.py (Composition Root)
                    /            |             \
                   v             v              v
          source/app/*     source/core/*   source/infra/*
      (Pygame UI, Views,   (Domain Logic,   (JSON Loaders &
       Input, Audio, Pool)  Entities, AI,    Repositories)
                            Rules, Ports)
                   \             ^              /
                    \            |             /
                     +--- implements Ports ---+
                          (Dependency Inversion)
```

### Quy tắc bất biến giữa các tầng (được kiểm chứng bằng AST Test)
1. **Tầng Core (`source/core/`) ở trung tâm:**
   - Hoàn toàn **framework-agnostic**: không import `pygame`, không gọi thao tác file I/O hay JSON trực tiếp (`json`, `os`, `pathlib` không xuất hiện trong logic lưu/tải của `core`).
   - Không import bất kỳ module nào từ `source.app` hoặc `source.infra`.
   - Giao tiếp với bên ngoài thông qua **5 Port (`ABC`)** đặt trong `source/core/ports.py`: `IInputProvider`, `ISaveStorage`, `IHudObserver`, `IAudioService`, `ILevelLoader`.
2. **Tầng Infrastructure (`source/infra/`) hướng vào Core:**
   - Chỉ import các DTO, Port và Exception từ `source/core/` (`LevelData`, `BalanceConfig`, `ModeConfig`, `SaveGame`, `ILevelLoader`, `ISaveStorage`, `InvalidLevelDataError`, `SaveCorruptedError`).
   - Đọc/ghi tệp trên đĩa tại `Path(__file__).resolve().parents[2] / "resources" / "data"`.
3. **Tầng Application (`source/app/`) hướng vào Core (và nối dây ở Composition Root):**
   - Duy nhất `source/app/bootstrap.py` (`create_app()`) và `source/app/states/base.py` (`AppContext`) đóng vai trò kết nối cả 3 tầng.
   - Các adapter (`PygameInputProvider`, `PygameAudioService`, `HudView`) thực thi cổng của `core` mà không làm `core` bị phụ thuộc ngược.
4. **Kiểm chứng tự động:** `tests/audit/test_architecture.py` kiểm tra toàn bộ cây cú pháp AST để bảo đảm:
   - Không có vòng lặp phụ thuộc (`circular dependency`).
   - Không có `pygame` trong `source/core`.
   - Không có `isinstance` hoặc `type()` trong `source/core/rules/`.

---

## 2. Cấu Trúc Gói (Package Structure Verification)

| Gói (Package) | File thành phần | Trách nhiệm chính | Phụ thuộc vào |
| :--- | :--- | :--- | :--- |
| Root | `main.py` | Gọi `source.app.bootstrap.run()` | `source.app.bootstrap` |
| `source.core` | `math2d.py`, `exceptions.py`, `ports.py`, `level.py`, `save.py` | Toán 2D bất biến, hệ phân cấp ngoại lệ, Port DIP, mô hình dữ liệu màn chơi & bản chụp Save | Thư viện chuẩn Python (`abc`, `dataclasses`, `enum`, `math`) |
| `source.core.ai` | `strategies.py` | 5 chiến lược AI kẻ địch & Boss (`IAIStrategy`) | `source.core.entities.base`, `math2d` |
| `source.core.entities` | `base.py`, `player.py`, `player_state.py`, `enemy.py`, `boss.py`, `items.py`, `projectiles.py`, `registry.py` | Thực thể miền, máy trạng thái Mario, Factory/Registry, hiệu ứng Item, đạn & bẫy lâu đài | `source.core.{math2d,exceptions,ports,save,ai}` |
| `source.core.rules` | `collision.py`, `rule_engine.py`, `session.py` | Va chạm liên tục sub-stepping (`CollisionSolver`), xử lý luật đa hình (`MarioRuleEngine`), mô phỏng bước cố định (`GameSession`) | `source.core.*` (0 import `pygame`/`infra`/`app`) |
| `source.infra` | `level_loader.py`, `json_save_storage.py`, `highscore_repository.py`, `settings_repository.py` | Adapter đọc/ghi JSON an toàn và kiểm định schema | `source.core.*`, chuẩn Python (`json`, `os`, `pathlib`, `datetime`) |
| `source.app` | `bootstrap.py`, `audio.py`, `pygame_input.py`, `pool.py` | Composition Root, Audio/Input Adapter, `GenericPool[T]` | `pygame`, `source.core.*`, `source.infra.*` (chỉ ở `bootstrap.py`) |
| `source.app.states` | `base.py`, `screens.py` | `AppContext` & 8 màn hình `UIScreenState` | `pygame`, `source.core.*`, `source.app.views.*`, `source.infra.*` (type/repo via `ctx`) |
| `source.app.views` | `sprites.py`, `world_views.py` | Cắt/cache sprite sheet + `LevelView`, `PlayerView`, `EnemyView`, `HudView`, `BossHpBar` | `pygame`, `source.core.*`, `source.app.pool` |

---

## 3. Phân Tích Hành Vi Động (Dynamic Behavior)

### 3.1. Luồng Khởi Động (Bootstrap Sequence)
1. `main.py` gọi `bootstrap.run()` → `create_app()`.
2. `create_app()` nạp `SettingsRepository().load()` để thiết lập màn hình (`800x480`, hỗ trợ `FULLSCREEN`) và âm lượng ban đầu cho `PygameAudioService`.
3. Khởi tạo các adapter: `PygameInputProvider`, `JsonSaveStorage`, `JsonLevelLoader`, `HighScoreRepository`.
4. Khởi tạo 3 `GenericPool` (`ScorePopUp`, `BrickPiece`, `FireBallEffect`, `warm_up_count=32`), truyền vào `HudView`.
5. Tiêm toàn bộ Port Adapter vào `GameSession(...)`, gọi `hud_view.attach(session)`.
6. Tạo `AppContext` và đặt màn hình ban đầu là `TitleMenuState()`.

### 3.2. Vòng Lặp Mô Phỏng 60 FPS (`PlayingState` ↔ `GameSession`)
1. `GameApp.run_loop()` khóa tốc độ `60 FPS` với `fixed_dt = 1.0 / 60.0` và gọi `step(fixed_dt)`.
2. `step()` chuyển `pygame.event` vào `active_state.handle_event()` (trong `PlayingState`, gọi `input_provider.notify_event(event)` để bắt chính xác `KEYDOWN` nhảy/bắn/tạm dừng).
3. `PlayingState.update(ctx, dt)` gọi:
   - `ctx.session.tick(dt)`:
     1. Đọc `InputState` từ `self.input_provider.get_input()`.
     2. Kiểm tra phím `pause_pressed`, đồng hồ đếm ngược (`TIME_OUT`), hoặc trạng thái `is_dead` (`_tick_dead_player`).
     3. Cập nhật `MovingPlatform` và `FireStick`.
     4. `_tick_player()`: ủy quyền `player.handle_input()` và `player.update()` cho `PlayerState`, bắn `FireBall`/`IceBall` nếu đủ điều kiện, áp dụng trọng lực đáp ứng (`effective_gravity`), và di chuyển qua `CollisionSolver.move_and_collide()`. Nếu cụng đầu lên gạch (`col.hit_ceiling`), gọi `rule_engine.resolve_block_bump()`.
     5. `_tick_enemies()`: kích hoạt enemy nằm trong `CameraWindow.is_active()` (hoặc Boss), gọi `enemy.think()` → `IAIStrategy.think()`, sinh projectile chờ (`HammerProjectile`, `EnemyFireBall`), áp dụng vật lý.
     6. `_tick_items()` và `_tick_projectiles()`.
     7. `_resolve_interactions()`: gọi lần lượt các phương thức đa hình trên `MarioRuleEngine` (Player-Enemy, Enemy-Enemy, Projectile-Projectile, Projectile-Enemy, Projectile-Player, Player-Item, Hazards/Goals).
     8. `_cleanup_entities()`, kiểm tra Boss bị hạ bằng HP `== 0`, cập nhật `CameraWindow`, phát SFX tích lũy, và gọi `self._notify_hud()` đẩy `HudSnapshot` cho `HudView`.
   - `ctx.hud_view.update_particles(dt)` cập nhật vị trí/vòng đời các hạt VFX trong pool.
   - Kiểm tra chuyển đổi `GameState` (`PAUSED -> PauseState`, `WON -> VictoryState`, `GAME_OVER/TIME_OUT -> GameOverState`).
4. `PlayingState.render()` gọi `render_world()` để vẽ lần lượt: nền/tile (`LevelView`) → item → firestick → enemy (`EnemyView`) → projectile → player (`PlayerView`) → HUD + particles (`HudView`).

### 3.3. Luồng Pause → Save → Load → Resume
1. Nhấn `ESC`/`P` trong lúc chơi → `GameSession.toggle_pause()` chuyển sang `GameState.PAUSED` → `PlayingState` chuyển sang `PauseState`.
2. Chọn **Save Game** → `AppContext.try_save_slot(1)` → `GameSession.save_to_slot(1)`:
   - `to_save_game()` đóng gói `SaveGame` bất biến chứa `PlayerSnapshot` (tọa độ, vận tốc, form, hướng, `star_timer`), danh sách `EnemySnapshot` của các enemy còn hoạt động, `triggered_blocks` (tọa độ các khối `?`/gạch đã kích hoạt), `camera_x`, `time_left`, `boss_rush_stage`.
   - `JsonSaveStorage.save(1, save_game)` gọi `data.validate()`, ghi ra `save_slot_1.json.tmp`, `flush()` + `os.fsync()`, rồi `os.replace()` thành `save_slot_1.json` (bảo toàn nguyên tử tránh hỏng file khi mất điện).
3. Chọn **Load Game** → `AppContext.try_load_slot(1)`:
   - Gọi `self.hud_view.reset_pools()` xóa sạch particle cũ.
   - `GameSession.load_from_slot(1)` đọc qua `JsonSaveStorage.load(1)` → `SaveGame.from_dict()` kiểm tra `schema_version == 1` và các ràng buộc miền → `load_from_save()` nạp lại màn chơi, đánh dấu lại `triggered_blocks`, tái tạo từng enemy qua `create_enemy()` + `restore_from_snapshot()`, khôi phục Mario qua `restore_from_snapshot()` và đẩy `_notify_hud()`.
   - Gọi `self.hud_view.attach(self.session)` và chuyển về `PlayingState()` tiếp tục chơi.

---

## 4. Xử Lý Dữ Liệu JSON (Không Nhầm Lẫn Với ERD Quan Hệ)

Dự án hoàn toàn **không dùng cơ sở dữ liệu quan hệ (SQL)** nên **không có ERD (Entity-Relationship Diagram)**. Thay vào đó, dữ liệu được lưu trữ thuần túy bằng **4 luồng JSON độc lập**, mỗi luồng có cấu trúc kiểm định riêng:

| Luồng dữ liệu | Đường dẫn tệp JSON | Lớp đọc/ghi (`infra`) | Mô hình đối tượng (`core`/`infra`) | Kiểm định & An toàn dữ liệu |
| :--- | :--- | :--- | :--- | :--- |
| **1. Định nghĩa màn chơi, cân bằng & chế độ** | `resources/data/levels/level_1..8*.json`, `balance.json`, `modes.json` | `JsonLevelLoader` (chỉ đọc) | `LevelData`, `TileMap`, `BalanceConfig`, `ModeConfig`, `EnemySpawn`, `ItemSpawn`, `MovingPlatform`, `WarpZone`, `Checkpoint`, `FireStickSpawn` | Kiểm tra đầy đủ khóa bắt buộc, lưới `tiles` hình chữ nhật, mọi ký tự thuộc `TileType`, `tile_size > 0`, `time_limit > 0`; sai ném `InvalidLevelDataError`. |
| **2. Lưu/Tải tiến trình (Save Slots)** | `resources/data/saves/save_slot_{n}.json` | `JsonSaveStorage` (đọc & ghi nguyên tử) | `SaveGame`, `PlayerSnapshot`, `EnemySnapshot` | Kiểm tra `schema_version == 1` (`SaveVersionMismatchError`), đủ khóa, khoảng hợp lệ `0 <= lives/coins <= 99`, `score >= 0`; ghi qua `.json.tmp` + `fsync` + `os.replace()`. |
| **3. Bảng xếp hạng Top-10** | `resources/data/highscores.json` | `HighScoreRepository` (đọc & ghi nguyên tử) | `dict[mode_id, list[HighScoreEntry]]` | Sắp xếp theo `(-score, clear_time)` giữ tối đa `10` bản ghi/mode; fallback `{}` nếu file chưa có hoặc JSON hỏng; ghi qua `.json.tmp` + `os.replace()`. |
| **4. Tùy chỉnh người dùng** | `resources/data/settings.json` | `SettingsRepository` (đọc & ghi nguyên tử) | `GameSettings(musicVolume, sfxVolume, fullscreen)` | Tự kẹp giá trị âm lượng trong `[0.0, 1.0]` (`clamped()`); fallback mặc định nếu file hỏng; ghi qua `.json.tmp` + `os.replace()`. |
