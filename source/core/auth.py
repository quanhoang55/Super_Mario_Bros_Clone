"""Domain models and validation rules for user authentication and leaderboard aggregation."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Mapping

from source.core.exceptions import AuthenticationError

USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_-]{3,18}$")
MIN_PASSWORD_LENGTH = 4
MAX_PASSWORD_LENGTH = 64


def validate_username(username: str) -> str:
    """Validate and normalize outer whitespace on a player username."""
    cleaned = username.strip()
    if not USERNAME_PATTERN.fullmatch(cleaned):
        raise AuthenticationError(
            "Username must be 3-18 characters using letters, numbers, '_' or '-'."
        )
    return cleaned


def validate_password(password: str) -> str:
    """Validate password length and non-blank requirement."""
    if len(password) < MIN_PASSWORD_LENGTH or len(password) > MAX_PASSWORD_LENGTH:
        raise AuthenticationError(
            f"Password must be {MIN_PASSWORD_LENGTH}-{MAX_PASSWORD_LENGTH} characters long."
        )
    if not password.strip():
        raise AuthenticationError("Password cannot be only spaces.")
    return password


@dataclass(frozen=True, slots=True)
class UserProfile:
    """Public player account summary without credential secrets."""

    username: str
    level_scores: Mapping[str, int] = field(default_factory=dict)
    updated_at: str = ""

    def __post_init__(self) -> None:
        sanitized = {
            str(level_id): max(0, int(score))
            for level_id, score in self.level_scores.items()
            if str(level_id)
        }
        object.__setattr__(self, "level_scores", MappingProxyType(sanitized))

    @property
    def total_score(self) -> int:
        """Sum of best scores earned across all levels in the game."""
        return sum(self.level_scores.values())

    @property
    def levels_completed(self) -> int:
        """Number of levels with a positive recorded high score."""
        return sum(1 for score in self.level_scores.values() if score > 0)


@dataclass(frozen=True, slots=True)
class LeaderboardEntry:
    """Ranked user record displayed on the global leaderboard."""

    rank: int
    username: str
    total_score: int
    levels_completed: int
    level_scores: Mapping[str, int] = field(default_factory=dict)
    updated_at: str = ""

    def __post_init__(self) -> None:
        sanitized = {
            str(level_id): max(0, int(score))
            for level_id, score in self.level_scores.items()
            if str(level_id)
        }
        object.__setattr__(self, "level_scores", MappingProxyType(sanitized))
