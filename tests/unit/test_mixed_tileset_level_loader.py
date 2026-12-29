"""Unit tests for mixed-tileset schema parsing and backward compatibility."""

from __future__ import annotations

import pytest

from source.core.exceptions import InvalidLevelDataError
from source.core.level import VALID_TILE_THEMES
from source.infra.level_loader import JsonLevelLoader


def test_vietnam_level_parses_all_four_tile_themes() -> None:
    loader = JsonLevelLoader()
    level = loader.load_level("vietnam_level")

    observed_themes = {
        level.tile_map.get_tile_theme(tx, ty, level.theme)
        for ty in range(level.tile_map.height)
        for tx in range(level.tile_map.width)
    }
    assert set(VALID_TILE_THEMES).issubset(observed_themes)

    # Confirm each sector carries its expected biome theme
    assert level.tile_map.get_tile_theme(2, 12, level.theme) == "overworld"
    assert level.tile_map.get_tile_theme(30, 11, level.theme) == "underground"
    assert level.tile_map.get_tile_theme(61, 9, level.theme) == "athletic"
    assert level.tile_map.get_tile_theme(91, 12, level.theme) == "castle"


def test_legacy_levels_1_through_8_remain_backward_compatible() -> None:
    loader = JsonLevelLoader()
    legacy_ids = [
        "level_1",
        "level_2",
        "level_3",
        "level_4",
        "level_5_boss",
        "level_6",
        "level_7",
        "level_8_final_boss",
    ]
    for lid in legacy_ids:
        level = loader.load_level(lid)
        assert level.tile_map.tile_themes == {}
        assert level.tile_map.get_tile_theme(0, 0, level.theme) == level.theme


def test_invalid_tile_theme_raises_validation_error() -> None:
    loader = JsonLevelLoader()
    bad_payload = {
        "level_id": "bad_theme_level",
        "name": "Bad Theme",
        "theme": "overworld",
        "bgm": "overworld",
        "tile_size": 32,
        "time_limit": 120,
        "spawn": {"x": 0, "y": 0},
        "tiles": ["..", "##"],
        "theme_zones": [{"min_tx": 0, "max_tx": 1, "theme": "volcano_unknown"}],
    }
    with pytest.raises(InvalidLevelDataError):
        loader.parse_level_dict(bad_payload)

    bad_tile_override = dict(bad_payload)
    bad_tile_override.pop("theme_zones")
    bad_tile_override["tile_themes"] = [{"tx": 0, "ty": 1, "theme": "desert_invalid"}]
    with pytest.raises(InvalidLevelDataError):
        loader.parse_level_dict(bad_tile_override)
