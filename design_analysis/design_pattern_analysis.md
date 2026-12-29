# Phân Tích Chi Tiết 3 GoF Design Patterns (Tài Liệu Bảo Vệ Đồ Án OOP)

Tài liệu này phân tích sâu **3 GoF Design Patterns** được trích xuất trực tiếp từ mã nguồn dự án **Super Mario Bros.** (Python 3.12 + Pygame 2.6), tương ứng với 3 bộ sơ đồ trong thư mục `design_patterns/`:

1. `design_patterns/pattern_01_state.{puml,svg,png}` — **State Pattern** *(Nhóm Behavioral)*
2. `design_patterns/pattern_02_factory_registry.{puml,svg,png}` — **Factory Method / Registry Pattern** *(Nhóm Creational)*
3. `design_patterns/pattern_03_observer.{puml,svg,png}` — **Observer Pattern** *(Nhóm Behavioral — cầu nối xuyên tầng Core ↔ App)*

> **Tính nhất quán theo yêu cầu checklist:** Bộ 3 pattern này bao phủ **2 nhóm GoF** (*Creational* và *Behavioral*), đồng thời có cơ chế kết nối trực tiếp xuyên ranh giới module giữa tầng nghiệp vụ (`source/core/`) và tầng trình bày (`source/app/`). Bên cạnh đó, mục cuối của tài liệu cũng liệt kê đầy đủ các GoF pattern thực sự khác đang tồn tại trong mã nguồn (*Strategy*, *Adapter*, và *UI Screen State*).

---

## 1. Pattern 01: State Pattern (Behavioral) — Trạng Thái Nhân Vật Mario

- **Sơ đồ minh họa:** `design_patterns/pattern_01_state.png` (`.svg`, `.puml`)
- **Phân loại GoF:** Behavioral Pattern
- **File mã nguồn thực tế:**
  - `source/core/entities/player.py` (`PlayerEntity`)
  - `source/core/entities/player_state.py` (`PlayerState`, `SmallMarioState`, `SuperMarioState`, `FireMarioState`, `IceMarioState`, `StarInvincibleState`, `DeadState`, `state_for_form`)
  - `source/core/entities/base.py` (`PlayerForm`)
- **File kiểm thử chứng minh:** `tests/unit/test_player_invariants_and_state.py`, `tests/test_ice_flower_player_integration.py`

### 1.1. Vấn đề thực tế cần giải quyết
Trong game Super Mario Bros., hành vi của nhân vật Mario thay đổi hoàn toàn tùy theo trạng thái hiện tại:
- **Chiều cao va chạm (AABB):** `SMALL` và `DeadState` cao `32.0px`, trong khi `BIG`, `FIRE`, `ICE` cao `48.0px` (và phải giữ nguyên tọa độ chân đứng khi biến hình để không bị rơi xuyên sàn).
- **Khả năng tương tác:** Chỉ `BIG`/`FIRE`/`ICE` mới phá được gạch (`can_break_bricks()`), chỉ `FIRE` bắn `FireBall` và `ICE` bắn `IceBall`, còn `DeadState` khóa hoàn toàn điều khiển, không nhặt vật phẩm (`can_collect_items() == False`).
- **Quy tắc chuyển đổi bất biến (Invariants):** Mario nhỏ (`SMALL`) khi ăn Fire Flower / Ice Flower trong `FireFlowerEffect` / `IceFlowerEffect` không được nhảy cóc lên `FIRE`/`ICE` mà phải qua `BIG`; khi bị trúng đòn (`take_hit()`), trạng thái giảm cấp tuần tự `FIRE/ICE -> BIG -> SMALL -> DeadState`.
- **Trạng thái bất tử tạm thời (Starman):** Khi nhặt Star, Mario bất tử trong `10.0s` nhưng **vẫn giữ nguyên hình dạng và khả năng bắn cầu lửa/băng** của form trước đó, rồi tự khôi phục đúng trạng thái cũ khi hết giờ.

Nếu gộp toàn bộ logic trên vào `PlayerEntity` bằng chuỗi `if self.form == ...` và các biến cờ `is_star`, `is_dead`, class `PlayerEntity` sẽ phình to, dễ phát sinh lỗi chuyển trạng thái sai (vi phạm SRP & OCP).

### 1.2. Lý do lựa chọn State Pattern
State Pattern đóng gói hành vi riêng của từng trạng thái vào các lớp con kế thừa từ `PlayerState(ABC)`. `PlayerEntity` giữ tham chiếu `_state: PlayerState` và ủy quyền trực tiếp mọi quyết định hành vi. Khi thêm form mới (ví dụ `IceMarioState`), ta chỉ thêm một lớp con kế thừa `PlayerState` mà gần như không phải sửa logic rẽ nhánh trong `PlayerEntity` hay `MarioRuleEngine`.

### 1.3. Các thành phần tham gia & vai trò
| Thành phần | Vị trí mã nguồn | Vai trò GoF | Trách nhiệm chính |
| :--- | :--- | :--- | :--- |
| `PlayerEntity` | `source/core/entities/player.py` | **Context** | Giữ `_state: PlayerState`, cung cấp `upgrade_to()`, `apply_star_invincibility()`, `restore_state()`, `take_hit()`, `kill_instantly()`, và ủy quyền `handle_input()`, `update()`, `can_shoot_projectile()`, `can_collect_items()`, `can_break_bricks()`. |
| `PlayerState(ABC)` | `source/core/entities/player_state.py` | **State (Abstract)** | Khai báo giao diện chung (`@abstractmethod form`, `@abstractmethod on_damage`) cùng hành vi mặc định (`handle_input`, `update`, `can_transition_to`, `height`, `can_break_bricks`). |
| `SmallMarioState` | `player_state.py` | **ConcreteState** | Form `SMALL` (32px); `on_damage()` đặt vận tốc nảy lên `-340.0` và trả về `DeadState()`. |
| `SuperMarioState` | `player_state.py` | **ConcreteState** | Form `BIG` (48px), phá được gạch; `on_damage()` đặt i-frame và trả về `SmallMarioState()`. |
| `FireMarioState` | `player_state.py` | **ConcreteState** | Form `FIRE` (48px), `can_shoot_projectile() == True`, `projectile_kind() == "fireball"`; `on_damage()` hạ xuống `SuperMarioState()`. |
| `IceMarioState` | `player_state.py` | **ConcreteState** | Form `ICE` (48px), `can_shoot_projectile() == True`, `projectile_kind() == "iceball"`; `on_damage()` hạ xuống `SuperMarioState()`. |
| `StarInvincibleState` | `player_state.py` | **ConcreteState / Wrapper** | Bao bọc `previous_state: PlayerState` (lai giữa *State* và *Decorator*). Ủy quyền `form`, `projectile_kind()`, `can_shoot_projectile()` về `previous_state`, chặn sát thương (`on_damage() -> self`), đếm ngược `timer` và gọi `player.restore_state(self.previous_state)` khi hết giờ. |
| `DeadState` | `player_state.py` | **ConcreteState (Terminal)** | Khóa `handle_input()` (`vx = 0.0`), `update()` rỗng, chặn nhặt item/phá gạch/nâng cấp. |
| `state_for_form()` | `player_state.py` | **Helper Factory** | Ánh xạ `PlayerForm` (`SMALL/BIG/FIRE/ICE`) sang lớp `PlayerState` tương ứng (dùng khi `upgrade_to()` và `restore_from_snapshot()`). |

*(Lưu ý: Tầng Presentation `source/app/states/` cũng áp dụng **GoF State Pattern thứ hai** gồm `AppContext` [Context] -> `UIScreenState(ABC)` [State] -> 8 màn hình cụ thể `TitleMenuState`, `LevelSelectState`, `PlayingState`, `PauseState`, `SettingsState`, `HighScoreState`, `GameOverState`, `VictoryState`.)*

### 1.4. Cơ chế vận hành tại Runtime (Luồng gọi hàm cụ thể)
1. **Khởi tạo:** `PlayerEntity.__init__()` gán `self._state = SmallMarioState()`.
2. **Mỗi tick mô phỏng:** `GameSession._tick_player()` gọi:
   - `self.player.handle_input(inp, dt)` → ủy quyền `self._state.handle_input(self, inp, dt)` (tính gia tốc, ma sát, coyote jump, jump buffer).
   - `self.player.update(dt)` → ủy quyền `self._state.update(self, dt)` (giảm `invincible_timer`, `shoot_cooldown`; nếu đang ở `StarInvincibleState` sẽ đếm ngược `timer` và tự gọi `player.restore_state(self.previous_state)` khi `<= 0`).
   - Khi nhấn nút bắn (`inp.action_pressed`), `GameSession` kiểm tra `self.player.can_shoot_projectile()` và lấy `self.player.state.projectile_kind()` để tạo `FireBall` hoặc `IceBall`.
3. **Khi trúng đòn:** `MarioRuleEngine` gọi `player.take_hit()`. Nếu không bất tử, `PlayerEntity` gọi `next_state = self._state.on_damage(self)`, gọi `self._apply_height_change(next_state.height)` để neo chân nhân vật, rồi gán `self._state = next_state`.
4. **Khi nhặt Starman:** `StarEffect.apply()` gọi `player.apply_star_invincibility(duration)` → bọc `_state` hiện tại vào `StarInvincibleState(self._state, dur)`. Nếu Mario đang bất tử mà ăn thêm Fire/Ice Flower, `upgrade_to()` vẫn cập nhật `new_state` bên trong `StarInvincibleState(new_state, self._state.timer)`.

### 1.5. Ưu điểm & Nhược điểm / Trade-off
- **Ưu điểm:** Loại bỏ `if/elif` theo form; bảo toàn bất biến chuyển đổi trạng thái (`DomainInvariantError` nếu nâng cấp sai hoặc dead Mario cố nâng cấp); `StarInvincibleState` không làm mất hình dạng gốc và hỗ trợ Save/Load qua `PlayerSnapshot(form, star_timer)`.
- **Nhược điểm:** Số lượng lớp tăng lên; `StarInvincibleState` giữ tham chiếu lồng `previous_state` nên khi serialize (`to_snapshot()`) và `upgrade_to()` cần kiểm tra `isinstance(self._state, StarInvincibleState)` để lấy đúng `timer` và bọc lại form mới.

---

## 2. Pattern 02: Factory Method / Registry Pattern (Creational) — Khởi Tạo Enemy & Item Theo Dữ Liệu JSON

- **Sơ đồ minh họa:** `design_patterns/pattern_02_factory_registry.png` (`.svg`, `.puml`)
- **Phân loại GoF:** Creational Pattern (biến thể Registry-based Factory Method phổ biến trong Python)
- **File mã nguồn thực tế:**
  - `source/core/entities/registry.py` (`_ENEMY_REGISTRY`, `_ITEM_REGISTRY`, `register_enemy`, `register_item`, `create_enemy`, `create_item`, `list_registered_enemies`, `list_registered_items`)
  - `source/core/entities/enemy.py` (`EnemyEntity`, `Goomba`, `Koopa`, `FlyKoopa`, `FireKoopa`, `Piranha`, `HammerBro`)
  - `source/core/entities/boss.py` (`BowserEntity`)
  - `source/core/entities/items.py` (`ItemEntity`, `Mushroom`, `LifeMushroom`, `FireFlower`, `IceFlower`, `Star`, `CoinItem`)
  - `source/core/rules/session.py` (`GameSession._populate_level_entities`, `GameSession.load_from_save`)
  - `source/core/rules/rule_engine.py` (`MarioRuleEngine.resolve_block_bump`)
  - `source/infra/level_loader.py` (`JsonLevelLoader`)
- **File kiểm thử chứng minh:** `tests/unit/test_rule_engine_and_registry.py`, `tests/test_save_load_roundtrip.py`

### 2.1. Vấn đề thực tế cần giải quyết
Toàn bộ 8 màn chơi (`resources/data/levels/level_1.json` .. `level_8_final_boss.json`) và các file save (`save_slot_*.json`) lưu định danh quái vật và vật phẩm dưới dạng chuỗi JSON thuần (`"goomba"`, `"koopa"`, `"fly_koopa"`, `"fire_koopa"`, `"piranha"`, `"hammer_bro"`, `"bowser"`, `"mushroom"`, `"life_mushroom"`, `"fire_flower"`, `"ice_flower"`, `"star"`, `"coin"`).

Nếu `GameSession` hoặc `MarioRuleEngine` tự viết câu lệnh `if type == "goomba": return Goomba(...) elif type == "bowser": ...`, thì tầng `rules` sẽ bị **ghép chặt (tight coupling)** với mọi lớp con cụ thể, vi phạm nguyên lý Đóng/Mở (OCP) mỗi khi thêm kẻ địch hay vật phẩm mới.

### 2.2. Lý do lựa chọn Factory / Registry Pattern
Cơ chế Decorator Registry trong `source/core/entities/registry.py` giải phóng hoàn toàn `GameSession` và `MarioRuleEngine` khỏi việc biết tên lớp cụ thể khi khởi tạo. Khi mở rộng thêm một loại quái vật mới (ví dụ `HammerBro` khi mở rộng chiến dịch), lập trình viên chỉ cần tạo class kế thừa `EnemyEntity` và gắn `@register_enemy("hammer_bro")` mà **không cần chỉnh sửa** `registry.py`, `session.py`, hay `rule_engine.py`.

### 2.3. Các thành phần tham gia & vai trò
| Thành phần | Vị trí mã nguồn | Vai trò GoF | Trách nhiệm chính |
| :--- | :--- | :--- | :--- |
| `registry.py` (`register_*`, `create_*`) | `source/core/entities/registry.py` | **Factory / Registry** | Quản lý từ điển `_ENEMY_REGISTRY` và `_ITEM_REGISTRY`; đăng ký qua decorator `@register_enemy` / `@register_item`; tạo đối tượng qua `create_enemy()` / `create_item()` và ném `EntityRegistryError` nếu trùng khóa hoặc khóa không tồn tại. |
| `EnemyEntity` | `source/core/entities/enemy.py` | **Abstract Product (Enemy)** | Giao diện đa hình chung cho mọi kẻ địch (`think`, `on_stomp`, `on_kick`, `on_hit_by_fireball`, `on_hit_by_ice`, `to_snapshot`). |
| `Goomba`, `Koopa`, `FlyKoopa`, `FireKoopa`, `Piranha`, `HammerBro`, `BowserEntity` | `enemy.py`, `boss.py` | **Concrete Products (Enemy)** | 7 loại quái vật tự đăng ký vào `_ENEMY_REGISTRY` khi module được nạp. |
| `ItemEntity` | `source/core/entities/items.py` | **Abstract Product (Item)** | Giao diện chung cho vật phẩm nhặt được, mang thuộc tính `effect: ItemEffect`. |
| `Mushroom`, `LifeMushroom`, `FireFlower`, `IceFlower`, `Star`, `CoinItem` | `source/core/entities/items.py` | **Concrete Products (Item)** | 6 loại vật phẩm tự đăng ký vào `_ITEM_REGISTRY`. |
| `GameSession`, `MarioRuleEngine` | `source/core/rules/` | **Clients** | Gọi `create_enemy()` / `create_item()` chỉ thông qua khóa chuỗi từ `LevelData`, `SaveGame`, hoặc `TileMap.block_contents`. |

### 2.4. Cơ chế vận hành tại Runtime (Luồng gọi hàm cụ thể)
1. **Import-time Registration:** Khi `source/core/rules/session.py` được nạp (dòng 8–10: `import source.core.entities.{boss,enemy,items}`), Python thực thi toàn bộ decorator `@register_enemy(...)` và `@register_item(...)`, điền đầy `_ENEMY_REGISTRY` (7 khóa) và `_ITEM_REGISTRY` (6 khóa).
2. **Khởi tạo màn chơi:** `JsonLevelLoader.load_level()` đọc JSON trả về `LevelData` chứa danh sách `EnemySpawn` và `ItemSpawn`. Sau đó `GameSession._populate_level_entities()` lặp qua `self.level.enemy_spawns` và gọi `create_enemy(sp.enemy_type, Vector2D(sp.x, sp.y), **kwargs)` (riêng `"bowser"` truyền thêm `hp`, `enrage_ratio`, `speed_scale`; `"piranha"` truyền `timer_offset`).
3. **Đập khối `?` / Brick:** Trong `MarioRuleEngine.resolve_block_bump()`, khi `tile_map.trigger_block(...)` trả về `("item", item_type)`, engine gọi `create_item(item_type, spawn_pos)` và đưa vào `session.spawn_item(item)`.
4. **Khôi phục màn chơi từ Save:** `GameSession.load_from_save(save_game)` tạo lại từng kẻ địch từ `EnemySnapshot` bằng `create_enemy(snap.enemy_type, Vector2D(snap.x, snap.y), facing=...)` rồi gọi `enemy.restore_from_snapshot(snap)`.

### 2.5. Ưu điểm & Nhược điểm / Trade-off
- **Ưu điểm:** Đạt chuẩn OCP và Data-Driven; giữ cho `source/core/rules/` không chứa bất kỳ lệnh kiểm tra kiểu `isinstance` nào (được test `test_rules_has_zero_isinstance_or_type_branching` ép buộc).
- **Nhược điểm:** Phụ thuộc vào thứ tự import (nếu chưa import module chứa class con thì registry sẽ rỗng — nhóm thiết kế đã chủ động khắc phục ở đầu file `source/core/rules/session.py` bằng 3 dòng import kèm `# noqa: F401`); đồng thời chữ ký `__init__` của các `ConcreteProduct` phải tương thích với `**kwargs` truyền vào `create_enemy()`.

---

## 3. Pattern 03: Observer Pattern (Behavioral, Cross-Layer Core ↔ App) — Đồng Bộ HUD & Sự Kiện Miền

- **Sơ đồ minh họa:** `design_patterns/pattern_03_observer.png` (`.svg`, `.puml`)
- **Phân loại GoF:** Behavioral Pattern *(Kết nối trực tiếp xuyên tầng Core ↔ App)*
- **File mã nguồn thực tế:**
  - `source/core/rules/session.py` (`GameSession`)
  - `source/core/ports.py` (`IHudObserver`, `HudSnapshot`)
  - `source/app/views/world_views.py` (`HudView`, `BossHpBar`)
  - `source/app/pool.py` (`GenericPool`, `ScorePopUp`, `BrickPiece`, `FireBallEffect`)
  - `source/app/bootstrap.py` (`create_app`) & `source/app/states/base.py` (`AppContext`)
  - `tests/conftest.py` (`SpyHudObserver`)
- **File kiểm thử chứng minh:** `tests/test_observer_unsubscribe_on_despawn.py`, `tests/test_boss_victory_flow.py`

### 3.1. Vấn đề thực tế cần giải quyết
Theo quy tắc Clean Architecture (`app -> core <- infra`), tầng nghiệp vụ `source/core/` **tuyệt đối không được import `pygame` hay `source/app/`** (được kiểm tra tự động bằng AST test `test_core_has_zero_pygame_imports` và `test_core_has_unidirectional_dependencies`). Tuy nhiên, mỗi khi điểm số, số xu, mạng, thời gian, máu Boss thay đổi, hoặc khi có sự kiện rời rạc xảy ra (`score_popup`, `brick_broken`, `enemy_frozen`, `boss_damaged`, `ice_shell_chain`, `checkpoint_reached`, `victory`), giao diện `HudView` ở tầng `source/app` cần được cập nhật ngay lập tức để vẽ HUD, thanh máu Bowser và phát hiệu ứng hạt (particles).

### 3.2. Lý do lựa chọn Observer Pattern
Kết hợp Observer Pattern với Nguyên lý Đảo ngược Phụ thuộc (**Dependency Inversion Principle — DIP**), `GameSession` (Subject trong `core`) không giữ tham chiếu tới `HudView` (Pygame UI), mà chỉ giữ danh sách các cổng trừu tượng `IHudObserver` nằm ngay trong `source/core/ports.py`. Nhờ đó:
- Tầng `core` đẩy (`push`) `HudSnapshot` bất biến và các sự kiện miền ra ngoài mà không phụ thuộc ngược vào `app`.
- Trong kiểm thử tự động (`pytest`), chỉ cần gắn `SpyHudObserver` chạy hoàn toàn headless không cần cửa sổ đồ họa Pygame.

### 3.3. Các thành phần tham gia & vai trò
| Thành phần | Vị trí mã nguồn | Vai trò GoF | Trách nhiệm chính |
| :--- | :--- | :--- | :--- |
| `GameSession` | `source/core/rules/session.py` | **Subject** | Quản lý `_observers: list[IHudObserver]` với `subscribe()`, `unsubscribe()`, `clear_observers()`, `observer_count`; phát sự kiện qua `emit_event()` và đẩy trạng thái qua `_notify_hud()`. |
| `IHudObserver(ABC)` | `source/core/ports.py` | **Observer (Interface / Port)** | Khai báo 2 phương thức trừu tượng `on_hud_updated(snapshot: HudSnapshot)` và `on_event(event_type, payload)`. |
| `HudSnapshot` | `source/core/ports.py` | **Immutable DTO** | Bản chụp chỉ đọc (`frozen=True, slots=True`) chứa `score`, `coins`, `lives`, `time_left`, `level_id`, `mode_id`, `player_form`, `game_state`, `boss_hp`, `boss_max_hp`, `boss_enraged`, `combo_multiplier`, `events`. |
| `HudView` | `source/app/views/world_views.py` | **ConcreteObserver (App)** | Thực thi `IHudObserver`; giữ `attach(session)` / `detach()` chống đăng ký trùng; lưu `latest_snapshot` để vẽ thanh HUD & `BossHpBar`; phản ứng `on_event()` bằng cách mượn `ScorePopUp`, `BrickPiece`, `FireBallEffect` từ `GenericPool`. |
| `SpyHudObserver` | `tests/conftest.py` | **ConcreteObserver (Test Spy)** | Ghi lại toàn bộ `snapshots` và `events` phục vụ kiểm thử headless. |

### 3.4. Cơ chế vận hành tại Runtime (Luồng gọi hàm cụ thể)
1. **Kết nối ban đầu (Composition Root):** Trong `source/app/bootstrap.py::create_app()`, `hud_view` được khởi tạo cùng 3 `GenericPool` (mỗi pool warm-up 32 phần tử), truyền vào `GameSession(..., observers=[hud_view])` và gọi `hud_view.attach(session)` để ghi nhớ `_attached_session`.
2. **Đẩy sự kiện tức thời trong frame:** Khi Mario phá gạch (`MarioRuleEngine.resolve_block_bump`), đóng băng quái (`EnemyEntity.on_hit_by_ice`), đánh Bowser (`BowserEntity._take_boss_damage`), hoặc kích hoạt combo (`award_combo_points`), `session.emit_event(event_type, payload)` được gọi → lặp qua `tuple(self._observers)` và gọi `obs.on_event(event_type, payload)`. `HudView.on_event()` nhận sự kiện và gọi `.acquire()` từ `score_pool`, `brick_pool`, hoặc `spark_pool` để tạo hiệu ứng.
3. **Đẩy ảnh chụp HUD cuối tick:** Cuối `GameSession.tick(dt)`, `_notify_hud()` kiểm tra Boss còn sống (`enemy.boss_status()`), đóng gói `HudSnapshot(...)`, và gọi `obs.on_hud_updated(snapshot)` cho mọi observer đang đăng ký.
4. **Hủy đăng ký an toàn khi despawn/đổi session:** `HudView.attach(new_session)` tự gọi `self._attached_session.unsubscribe(self)` nếu từng gắn vào session khác; `HudView.detach()` hủy đăng ký sạch sẽ (được kiểm chứng bởi `tests/test_observer_unsubscribe_on_despawn.py`).

### 3.5. Ưu điểm & Nhược điểm / Trade-off
- **Ưu điểm:** Tách bạch hoàn toàn mô phỏng vật lý thuần Python khỏi lớp hiển thị Pygame; hỗ trợ đa observer (UI + Test Spy + Logger tiềm năng); không tốn chi phí polling ngược trạng thái nội bộ của `GameSession`.
- **Nhược điểm:** `GameSession._notify_hud()` tạo một `HudSnapshot` mới sau mỗi `tick(dt)` (60 lần/giây) bất kể giá trị HUD có đổi hay không; nếu quên gọi `detach()` / `unsubscribe()` khi hủy view cũ trong ứng dụng dài hạn có thể giữ tham chiếu bộ nhớ (dangling observer).

---

## 4. Ghi Nhận Bổ Sung Các GoF Pattern Khác Hiện Hữu Trong Mã Nguồn

Để bảo đảm phân tích trung thực 100% toàn bộ kiến trúc dự án, ngoài 3 pattern chính đã dựng sơ đồ ở trên, mã nguồn còn triển khai thực sự các GoF pattern sau:

1. **Strategy Pattern (Behavioral) — AI Kẻ Địch & Hiệu Ứng Vật Phẩm:**
   - `source/core/ai/strategies.py`: `IAIStrategy(ABC)` với 5 chiến lược cụ thể `PatrolStrategy`, `AmbushStrategy`, `ChaseStrategy`, `HammerBroStrategy`, `BossPhaseStrategy`. Đặc biệt `FlyKoopa.on_stomp()` **hoán đổi chiến lược ngay tại runtime** từ `ChaseStrategy` sang `PatrolStrategy` khi rụng cánh.
   - `source/core/entities/items.py`: `ItemEffect(ABC)` với 6 lớp cụ thể (`MushroomEffect`, `LifeMushroomEffect`, `FireFlowerEffect`, `IceFlowerEffect`, `StarEffect`, `CoinEffect`) được gắn vào `ItemEntity.effect`.
2. **Adapter Pattern (Structural) — Thích Ứng Cổng DIP Với Pygame & JSON:**
   - Các Port định nghĩa trong `source/core/ports.py` (`IInputProvider`, `IAudioService`, `ISaveStorage`, `ILevelLoader`) được chuyển đổi (adapt) sang API cụ thể bởi:
     - `PygameInputProvider(IInputProvider)` (`source/app/pygame_input.py`) chuyển trạng thái bàn phím Pygame sang `InputState`.
     - `PygameAudioService(IAudioService)` (`source/app/audio.py`) chuyển lệnh âm thanh logic sang `pygame.mixer`.
     - `JsonSaveStorage(ISaveStorage)` (`source/infra/json_save_storage.py`) và `JsonLevelLoader(ILevelLoader)` (`source/infra/level_loader.py`) chuyển đọc/ghi file JSON sang domain model `SaveGame` / `LevelData`.
3. **State Pattern Thứ Hai (Behavioral) — Quản Lý Màn Hình UI:**
   - `source/app/states/base.py` & `screens.py`: `AppContext` điều phối chuyển màn hình thông qua `UIScreenState(ABC)` với 8 trạng thái cụ thể (`TitleMenuState`, `LevelSelectState`, `PlayingState`, `PauseState`, `SettingsState`, `HighScoreState`, `GameOverState`, `VictoryState`).

*(Các thành phần như vòng lặp chính `GameApp.run_loop()` hay `GenericPool[T]` trong `source/app/pool.py` [Object Pool] **không** được tính vào nhóm 3 GoF Patterns chuẩn để bảo đảm tính học thuật chính xác khi bảo vệ.)*

---

## 5. Ghi Chú Phân Công Thành Viên (TV1 & TV2) & Ranh Giới Module

- **Thực trạng kho mã nguồn:** Trong thư mục dự án không tồn tại lịch sử `git` (`No git history`) và không có file README/metadata phân công tác giả cụ thể cho từng file.
- **Đề xuất phân tách trách nhiệm logic theo kiến trúc 2 module để trình bày bảo vệ:**
  - **Module TV1 (Core Domain & Simulation Logic — `source/core/`):** Sở hữu State Pattern (`PlayerEntity` + `PlayerState`), Factory/Registry Pattern (`registry.py` + `EnemyEntity`/`ItemEntity` hierarchy), Strategy Pattern (`IAIStrategy`, `ItemEffect`), các Domain Port (`ports.py`), và `GameSession` / `MarioRuleEngine` / `CollisionSolver`.
  - **Module TV2 (Presentation, Adapters & Persistence — `source/app/` & `source/infra/`):** Sở hữu ConcreteObserver (`HudView`, `BossHpBar`), UI State Pattern (`AppContext`, `UIScreenState`), Render Views (`LevelView`, `PlayerView`, `EnemyView`, `SpriteLibrary`), và các Adapter (`PygameInputProvider`, `PygameAudioService`, `JsonLevelLoader`, `JsonSaveStorage`, `HighScoreRepository`, `SettingsRepository`).
  - **Cầu nối TV1 ↔ TV2:** Thể hiện rõ nhất ở **Pattern 03 (Observer)**: `GameSession` (TV1) phát `HudSnapshot` & domain events qua `IHudObserver` (Port của TV1) cho `HudView` (TV2) hiển thị và kích hoạt hiệu ứng particle; ngoài ra `bootstrap.py` (TV2) tiêm toàn bộ Adapter TV2 vào `GameSession` (TV1).
