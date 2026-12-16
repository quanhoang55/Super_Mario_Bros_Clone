"""Atomic JSON account authentication and total-score leaderboard repository."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from source.core.auth import (
    LeaderboardEntry,
    UserProfile,
    validate_password,
    validate_username,
)
from source.core.exceptions import AuthenticationError
from source.core.ports import IAccountRepository

DEFAULT_USERS_PATH = (
    Path(__file__).resolve().parents[2] / "resources" / "data" / "users.json"
)

_SCRYPT_N = 16384
_SCRYPT_R = 8
_SCRYPT_P = 1
_SCRYPT_DKLEN = 32
_DUMMY_SALT = b"0123456789abcdef"


def _hash_password(password: str, salt: bytes | None = None) -> str:
    salt_bytes = salt if salt is not None else os.urandom(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt_bytes,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=_SCRYPT_DKLEN,
    )
    return f"scrypt${salt_bytes.hex()}${digest.hex()}"


def _verify_password(password: str, stored_hash: str) -> bool:
    parts = stored_hash.split("$")
    if len(parts) != 3 or parts[0] != "scrypt":
        return False
    try:
        salt_bytes = bytes.fromhex(parts[1])
        expected_digest = bytes.fromhex(parts[2])
    except ValueError:
        return False
    candidate_digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt_bytes,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=len(expected_digest),
    )
    return hmac.compare_digest(candidate_digest, expected_digest)


def _dummy_verify(password: str) -> None:
    hashlib.scrypt(
        password.encode("utf-8"),
        salt=_DUMMY_SALT,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=_SCRYPT_DKLEN,
    )


class JsonAccountRepository(IAccountRepository):
    """Persists player accounts, scrypt password hashes, and per-level best scores."""

    def __init__(self, file_path: Path | None = None) -> None:
        self.file_path = file_path or DEFAULT_USERS_PATH

    def _read_all(self) -> dict[str, dict[str, Any]]:
        if not self.file_path.exists():
            return {}
        try:
            raw = json.loads(self.file_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise AuthenticationError(f"Unable to read accounts store: {exc}") from exc
        if not isinstance(raw, dict):
            return {}
        users = raw.get("users", raw)
        if not isinstance(users, dict):
            return {}
        cleaned: dict[str, dict[str, Any]] = {}
        for key, record in users.items():
            if isinstance(record, dict) and isinstance(record.get("username"), str):
                cleaned[str(key).lower()] = dict(record)
        return cleaned

    def _write_all(self, users: dict[str, dict[str, Any]]) -> None:
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps({"schema_version": 1, "users": users}, indent=2)
        tmp = self.file_path.with_suffix(".json.tmp")
        try:
            with tmp.open("w", encoding="utf-8") as fh:
                fh.write(payload)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, self.file_path)
        except OSError as exc:
            if tmp.exists():
                tmp.unlink(missing_ok=True)
            raise AuthenticationError(f"Failed persisting account data: {exc}") from exc

    @staticmethod
    def _to_profile(record: dict[str, Any]) -> UserProfile:
        raw_scores = record.get("level_scores", {})
        level_scores: dict[str, int] = {}
        if isinstance(raw_scores, dict):
            for lid, val in raw_scores.items():
                try:
                    level_scores[str(lid)] = max(0, int(val))
                except (TypeError, ValueError):
                    continue
        return UserProfile(
            username=str(record["username"]),
            level_scores=level_scores,
            updated_at=str(record.get("updated_at", "")),
        )

    def register(self, username: str, password: str) -> UserProfile:
        clean_user = validate_username(username)
        clean_pass = validate_password(password)
        key = clean_user.lower()

        users = self._read_all()
        if key in users:
            raise AuthenticationError(f"Username '{clean_user}' is already registered.")

        now = datetime.now(UTC).isoformat(timespec="seconds")
        record = {
            "username": clean_user,
            "password_hash": _hash_password(clean_pass),
            "level_scores": {},
            "created_at": now,
            "updated_at": now,
        }
        users[key] = record
        self._write_all(users)
        return self._to_profile(record)

    def authenticate(self, username: str, password: str) -> UserProfile:
        cleaned = username.strip()
        if not cleaned or not password:
            raise AuthenticationError("Enter both username and password.")
        users = self._read_all()
        record = users.get(cleaned.lower())
        if record is None:
            _dummy_verify(password)
            raise AuthenticationError("Invalid username or password.")

        stored_hash = str(record.get("password_hash", ""))
        if not _verify_password(password, stored_hash):
            raise AuthenticationError("Invalid username or password.")
        return self._to_profile(record)

    def get_user(self, username: str) -> UserProfile | None:
        cleaned = username.strip()
        if not cleaned:
            return None
        users = self._read_all()
        record = users.get(cleaned.lower())
        return self._to_profile(record) if record is not None else None

    def record_level_score(
        self, username: str, level_id: str, score: int
    ) -> tuple[UserProfile, bool]:
        cleaned = username.strip()
        if not cleaned:
            raise AuthenticationError(
                "Cannot record score without an authenticated username."
            )
        if not level_id:
            raise AuthenticationError("level_id cannot be empty.")

        clean_score = max(0, int(score))
        users = self._read_all()
        key = cleaned.lower()
        record = users.get(key)
        if record is None:
            raise AuthenticationError(f"Account '{cleaned}' was not found.")

        raw_scores = record.get("level_scores")
        level_scores: dict[str, int] = (
            dict(raw_scores) if isinstance(raw_scores, dict) else {}
        )
        prev_best = max(0, int(level_scores.get(level_id, 0)))
        is_new_best = clean_score > prev_best
        if is_new_best:
            level_scores[level_id] = clean_score
            record["level_scores"] = level_scores
            record["updated_at"] = datetime.now(UTC).isoformat(timespec="seconds")
            users[key] = record
            self._write_all(users)
        return self._to_profile(record), is_new_best

    def get_leaderboard(self) -> list[LeaderboardEntry]:
        users = self._read_all()
        profiles = [self._to_profile(record) for record in users.values()]
        profiles.sort(
            key=lambda p: (-p.total_score, -p.levels_completed, p.username.lower()),
        )
        return [
            LeaderboardEntry(
                rank=idx + 1,
                username=profile.username,
                total_score=profile.total_score,
                levels_completed=profile.levels_completed,
                level_scores=profile.level_scores,
                updated_at=profile.updated_at,
            )
            for idx, profile in enumerate(profiles)
        ]
