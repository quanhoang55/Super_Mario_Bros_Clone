# Super Mario Bros. — Clean Architecture & OOP Study Guide

A 2D platformer built in **Python 3.12** and **Pygame 2.6** (`uv`), featuring an 8-level campaign (`1-1` through `1-8`), **Boss Rush**, **Time Attack**, atomic Save/Load persistence, and a headless `pytest` suite.

---

## Quick Commands

```bash
# Run the game
uv run main.py

# Run all automated tests headlessly
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy uv run pytest -q

# Format & lint
uv run ruff check .
uv run ruff format --check .
```

---

## System Architecture (3-Tier Unidirectional Dependencies)

Dependency rule: **`app -> core <- infra`**

```text
source/
├── core/                  # Pure Python domain (ZERO `import pygame` allowed)
│   ├── math2d.py          # Value objects: immutable Vector2D, AABB, swept_intersects()
│   ├── ports.py           # Abstract interfaces (DIP): IInputProvider, ISaveStorage, IHudObserver, IAudioService, ILevelLoader
│   ├── exceptions.py      # Custom domain exception hierarchy (MarioGameError)
│   ├── level.py           # TileMap, LevelData, MovingPlatform, CameraWindow, BalanceConfig
│   ├── save.py            # SaveGame, PlayerSnapshot, EnemySnapshot serialization & validation
│   ├── ai/
│   │   └── strategies.py  # GoF Strategy Pattern for enemy & boss AI
│   ├── entities/
│   │   ├── base.py        # Abstract Entity & CharacterEntity, GameState/PlayerForm/EnemyState enums
│   │   ├── player.py      # PlayerEntity (domain invariants, responsive jump/fall physics)
│   │   ├── player_state.py# GoF State Pattern (Small, Big, Fire, Ice, Star, Dead)
│   │   ├── enemy.py       # Goomba, Koopa, FlyKoopa, FireKoopa, Piranha, HammerBro
│   │   ├── boss.py        # BowserEntity (3-phase boss AI & Axe collapse)
│   │   ├── items.py       # ItemEntity + polymorphic ItemEffect commands
│   │   ├── projectiles.py # FireBall, IceBall, SlidingIceBlock, KoopaShell, HammerProjectile, FireStick
│   │   └── registry.py    # GoF Factory / Registry decorators (@register_enemy, @register_item)
│   └── rules/
│       ├── collision.py   # Sub-stepped swept AABB CollisionSolver
│       ├── rule_engine.py # Polymorphic MarioRuleEngine (zero isinstance/type branching)
│       └── session.py     # GameSession orchestrator & GoF Observer subject
├── infra/                 # External JSON I/O adapters implementing core ports
│   ├── level_loader.py    # JsonLevelLoader (ILevelLoader)
│   ├── json_save_storage.py # Atomic JsonSaveStorage (ISaveStorage)
│   ├── highscore_repository.py # Top-10 HighScoreRepository per mode
│   └── settings_repository.py  # SettingsRepository (volume & fullscreen)
└── app/                   # Pygame presentation & composition root
    ├── bootstrap.py       # Sole Composition Root wiring infra -> core -> app
    ├── audio.py           # PygameAudioService (IAudioService)
    ├── pygame_input.py    # PygameInputProvider (IInputProvider)
    ├── pool.py            # GenericPool[T] object pool for particles & debris
    ├── states/            # UI screen state machine (Title, LevelSelect, Playing, Pause, Settings, Victory, GameOver)
    └── views/             # SpriteLibrary & World/HUD renderers (HudView implements IHudObserver)
```

---

## OOP & Design Patterns Map (Where to Study Each Concept)

| Concept / Pattern | Where in the Codebase | Key Teaching Point |
| :--- | :--- | :--- |
| **Encapsulation & Invariants** | `source/core/entities/player.py` (`_lives`, `_coins`, `upgrade_to`) | Protects domain rules: lives `[0..99]`, coin `100 -> 1-UP` rollover, and `SMALL -> BIG -> FIRE/ICE` upgrade guard. |
| **Inheritance & Abstraction (ABC)** | `source/core/entities/base.py` (`Entity`, `CharacterEntity`) | Shared spatial geometry (`aabb`, `position`, `velocity`) and abstract `update(dt)` contract. |
| **Polymorphism (No `type()` / `isinstance()` in rules)** | `source/core/rules/rule_engine.py` + `enemy.py` / `items.py` / `projectiles.py` | Rules call `enemy.on_stomp(...)` or `projectile.apply_to_enemy(...)` dynamically instead of `if/elif` type checks. |
| **Dependency Inversion Principle (DIP)** | `source/core/ports.py` + `source/app/bootstrap.py` | `GameSession` depends only on `ILevelLoader`, `ISaveStorage`, `IInputProvider`, `IAudioService`, and `IHudObserver` ABCs. |
| **GoF State Pattern** | `source/core/entities/player_state.py` (`PlayerState` subclasses) & `source/app/states/` (`UIScreenState`) | Replaces huge `if form == ...` / `if screen == ...` blocks with dedicated state objects (`SmallMarioState`, `FireMarioState`, `StarInvincibleState`, `DeadState`). |
| **GoF Strategy Pattern** | `source/core/ai/strategies.py` (`IAIStrategy`) & `source/core/entities/items.py` (`ItemEffect`) | Swaps enemy behaviors (`PatrolStrategy`, `AmbushStrategy`, `ChaseStrategy`, `HammerBroStrategy`, `BossPhaseStrategy`) independently of entity classes. |
| **GoF Observer Pattern** | `source/core/rules/session.py` (`subscribe`/`emit_event`) + `source/app/views/world_views.py` (`HudView`) | Decouples simulation logic from UI rendering, boss HP bar updates, camera shake, and particle effects. |
| **GoF Factory / Registry Pattern** | `source/core/entities/registry.py` (`@register_enemy`, `@register_item`) | Maps JSON string keys (`"hammer_bro"`, `"ice_flower"`) to Python classes without central switch statements. |
| **Generic Object Pool** | `source/app/pool.py` (`GenericPool[T]`) | Reuses `ScorePopUp`, `BrickPiece`, and `FireBallEffect` objects across frames to avoid allocation churn. |
