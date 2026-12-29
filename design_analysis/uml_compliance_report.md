# Báo Cáo Kiểm Định Mức Độ Tuân Thủ Yêu Cầu OOP & UML 2.5

Báo cáo này đối chiếu **hiện trạng thực tế** của toàn bộ mã nguồn dự án **Super Mario Bros.** (Python 3.12 + Pygame 2.6) với **bộ tiêu chí kiểm tra đồ án OOP (6 hạng mục)**, nêu trung thực những điểm đã đạt, những điểm còn thiếu hoặc chưa đủ bằng chứng kiểm chứng, và các bước cần hoàn thiện trước buổi bảo vệ.

---

## 1. Bảng Đối Chiếu Tuân Thủ (Compliance Checklist)

| STT | Yêu cầu đồ án | Trạng thái | Bằng chứng thực tế trong dự án | Thiếu sót / Rủi ro cần lưu ý |
| :-: | :--- | :---: | :--- | :--- |
| **1** | **Ít nhất 20 class có ý nghĩa nghiệp vụ** | **ĐẠT** | Dự án có **hơn 60 class / ABC / Dataclass / Enum** có vai trò rõ ràng trải khắp 3 tầng (`source/core/`: 44+ kiểu thực thể, state, strategy, rule, math, save, exception; `source/infra/`: 6 repository/loader/DTO; `source/app/`: 19 UI state, view, adapter, pool). Xem chi tiết tại `design_analysis/class_inventory.md`. | Một số dataclass chỉ là DTO cấu hình (`EnemySpawn`, `ItemSpawn`, `FireStickSpawn`), nhưng ngay cả khi chỉ đếm các class có hành vi phức tạp vẫn vượt xa ngưỡng 20 class (trên 45 class hành vi). |
| **2** | **Phân tầng gói & tách module rõ ràng giữa TV1 và TV2** | **ĐẠT MỘT PHẦN** | Tầng kiến trúc 3 lớp `app -> core <- infra` được tách bạch vật lý qua 3 package (`source/core/`, `source/infra/`, `source/app/`) và ép buộc tự động bằng AST test trong `tests/audit/test_architecture.py` (0 import `pygame` trong `core`, 0 phụ thuộc ngược, 0 `isinstance` trong `rules`). | **Thiếu bằng chứng sở hữu tác giả:** Kho mã nguồn không có lịch sử git (`No git history`) và không có tài liệu phân công TV1/TV2. Vì vậy chỉ có thể **quy ước phân tách theo ranh giới kiến trúc** (`Core` vs `App/Infra`), chưa thể chứng minh bằng commit git ai viết file nào. |
| **3** | **Ít nhất 3 GoF Design Patterns thuộc >= 2 nhóm GoF** | **ĐẠT** | Mã nguồn cài đặt thực chất nhiều GoF pattern trải đủ **cả 3 nhóm**: *Creational* (Factory/Registry trong `registry.py`), *Structural* (Adapter trong `app/` & `infra/` thực thi các Port trong `ports.py`), và *Behavioral* (State trong `player_state.py` & `app/states/`, Strategy trong `ai/strategies.py` & `items.py`, Observer trong `session.py` ↔ `world_views.py`). | Bộ 3 sơ đồ được dựng (`State` [Behavioral], `Factory/Registry` [Creational], `Observer` [Behavioral]) thỏa mãn >= 3 pattern từ >= 2 nhóm GoF mà **không** đếm nhầm Game Loop hay `GenericPool` (Object Pool). |
| **4** | **Mỗi thành viên có >= 1 pattern & >= 1 kết nối có ý nghĩa giữa module TV1 và TV2** | **ĐẠT VỀ CẤU TRÚC / THIẾU BẰNG CHỨNG TÁC GIẢ** | Nếu quy ước TV1 phụ trách `source/core/` (State, Factory/Registry, Strategy) và TV2 phụ trách `source/app/` + `source/infra/` (UI State, ConcreteObserver `HudView`, các Adapter `PygameInputProvider`/`PygameAudioService`/`JsonSaveStorage`/`JsonLevelLoader`), cả 2 thành viên đều có pattern rõ ràng. Kết nối xuyên module tiêu biểu là **Observer** (`GameSession` → `IHudObserver` ← `HudView`) và **Ports & Adapters** (`create_app()` tiêm Adapter vào `GameSession`). | Cần thống nhất và ghi rõ bảng phân công TV1/TV2 vào `README.md` hoặc báo cáo nộp kèm để khớp lời khai khi vấn đáp (do thiếu `git log`). |
| **5** | **Đủ bộ sơ đồ UML 2.5 (Class tổng thể >= 20 class, Package, State Machine, >= 4 Dynamic/Sequence TV1 & TV2, 3 GoF Patterns)** | **CHƯA ĐỦ TOÀN BỘ BỘ SƠ ĐỒ** | Trước thời điểm phân tích này, kho mã nguồn **chưa có bất kỳ file UML/PlantUML nào**. Phiên làm việc hiện tại đã tạo **3 bộ sơ đồ GoF Pattern chuẩn UML 2.5** (`.puml`, `.svg`, `.png`) trong `design_patterns/` và **4 báo cáo phân tích** trong `design_analysis/`. | **Vẫn còn thiếu** các sơ đồ UML rời sau nếu hội đồng yêu cầu nộp file hình ảnh đầy đủ: (a) Unified Class Diagram (>= 20 class), (b) Package Diagram (`app -> core <- infra`), (c) State Machine Diagram (`PlayerForm`/`GameState`), và (d) >= 4 Sequence/Activity Diagrams cho luồng TV1 & TV2. |
| **6** | **Xử lý dữ liệu JSON rõ ràng (không nhầm lẫn với ERD quan hệ)** | **ĐẠT** | Có 4 luồng JSON tách biệt (`levels/*.json` + `balance.json` + `modes.json` qua `JsonLevelLoader`; `save_slot_*.json` qua `JsonSaveStorage` & `SaveGame`; `highscores.json` qua `HighScoreRepository`; `settings.json` qua `SettingsRepository`). Tất cả có kiểm tra schema/version và ghi nguyên tử `.tmp -> os.replace()`. Không dùng SQL/ERD. | Mức độ kiểm chứng: đọc cấu trúc JSON & loader cho thấy `SaveGame` kiểm tra rất chặt (`SAVE_SCHEMA_VERSION = 1`, `SaveCorruptedError`, `SaveVersionMismatchError`), trong khi `HighScoreRepository` và `SettingsRepository` tự fallback giá trị mặc định nếu file hỏng. |

---

## 2. Chi Tiết Các Phát Hiện Tốt (Điểm Mạnh Khi Bảo Vệ)

1. **Tính kỷ luật Clean Architecture được kiểm chứng bằng mã kiểm thử tự động:**
   - File `tests/audit/test_architecture.py` chạy phân tích cú pháp AST trên toàn bộ `source/` để khẳng định:
     - `source/core/` có **0 import `pygame`**.
     - `source/core/` có **0 import từ `source.infra` hoặc `source.app`**.
     - `source/core/rules/` có **0 lệnh `isinstance()` hoặc `type()`** — toàn bộ xử lý va chạm dùng đa hình (polymorphic dispatch).
     - Toàn bộ `source/` có **0 khối `except: pass` rỗng**.
2. **Đa hình thực chất thay thế rẽ nhánh kiểu:**
   - `MarioRuleEngine` chỉ gọi các hook đa hình trên `EnemyEntity` (`can_be_stomped()`, `hurts_player_on_side()`, `hurts_player_on_top()`, `is_kickable()`, `on_stomp()`, `on_kick()`, `on_hit_by_fireball()`, `on_hit_by_ice()`, `on_bridge_collapse()`), trên `ProjectileEntity` (`apply_to_enemy()`, `apply_to_player()`, `collide_with_projectile()`), và trên `ItemEntity.effect.apply()`.
3. **Phủ kiểm thử headless phong phú:**
   - Thư mục `tests/` gồm **13 file test** (unit test, architecture audit test, smoke boot test, integration test cho Save/Load round-trip, save hỏng, Boss victory, Ice Flower, Hammer Bro, mở rộng level, và Observer unsubscribe).

---

## 3. Các Điểm Không Nhất Quán Kỹ Thuật & Khoảng Trống Cần Trung Thực Báo Cáo

1. **Monkey-patch nhẹ ở đầu `source/core/rules/session.py` (dòng 32–60):**
   - Để tránh circular import hoặc giữ `EnemyEntity` không phụ thuộc ngược `BowserEntity`, `session.py` gán động `on_bridge_collapse` và `boss_status` lên `EnemyEntity` và ghi đè trên `BowserEntity` (`# type: ignore[attr-defined]`, `# type: ignore[method-assign]`).
   - *Đánh giá trung thực:* Về mặt runtime chạy tốt và giữ `rule_engine.py` sạch khỏi `isinstance(..., BowserEntity)`, nhưng về mặt thiết kế tĩnh OOP chuẩn thì nên khai báo hai phương thức mặc định này trực tiếp trên `EnemyEntity` trong `enemy.py` và override thẳng trong `BowserEntity` (`boss.py`) sẽ chuẩn mực hơn (ghi chú để trả lời nếu giảng viên hỏi).
2. **Thiếu `git` history / metadata phân công TV1 & TV2:**
   - Lệnh kiểm tra git trong workspace trả về `"No git history"`. Không có file nào ghi tên TV1 hay TV2. Báo cáo kiến trúc phải nêu rõ sự phân công TV1/TV2 hiện tại là **đề xuất suy luận theo ranh giới tầng module**, không bịa đặt lịch sử commit.
3. **Các sơ đồ UML tổng thể chưa xuất thành file ảnh riêng:**
   - Hiện tại `design_patterns/` chứa đúng **3 bộ sơ đồ GoF Design Pattern** theo yêu cầu bước này. Nếu môn học yêu cầu nộp đủ các sơ đồ UML bổ sung (*Unified Class Diagram*, *Package Diagram*, *State Machine Diagram*, *4 Sequence Diagrams*), sinh viên cần tạo thêm các sơ đồ này trước ngày bảo vệ.

---

## 4. Khuyến Nghị Hành Động Tiếp Theo Cho Nhóm (Không Sửa Source Code Game)

1. **Bổ sung bảng phân công TV1/TV2 chính thức** (ví dụ: TV1 chịu trách nhiệm `source/core/` và unit tests; TV2 chịu trách nhiệm `source/infra/`, `source/app/`, JSON levels/assets và integration tests) trong slide thuyết trình và tài liệu nộp bài.
2. **Dựng thêm các sơ đồ UML còn thiếu** dựa trên dữ liệu đã kiểm kê trong `design_analysis/class_inventory.md` và `design_analysis/architecture_analysis.md`:
   - 1 Unified Class Diagram (20–30 class cốt lõi).
   - 1 Package Diagram (`main.py` → `app` → `core` ← `infra`).
   - 1 State Machine Diagram cho `PlayerState` + `GameState`.
   - 4 Sequence Diagrams (ví dụ: *TV1: Simulation Tick & Combat*, *TV1: Player State Upgrade/Damage*, *TV2: Bootstrap & UI Screen Transitions*, *TV1↔TV2: Pause → Save → Load → Resume + HUD Observer*).
3. **Chuẩn bị câu trả lời phòng thủ cho phần `session.py` dòng 32–60:** Giải thích mục đích tránh phụ thuộc vào tên class `BowserEntity` trong `rule_engine.py`, đồng thời thừa nhận phương án tối ưu hơn là định nghĩa phương thức ảo trên `EnemyEntity`.
