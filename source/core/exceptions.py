"""Domain exception hierarchy for Super Mario Bros."""

from __future__ import annotations


class MarioGameError(Exception):
    """Base domain exception for all Super Mario Bros. errors."""


class InvalidLevelDataError(MarioGameError):
    """Raised when level, balance, or mode JSON data fails validation."""


class SaveCorruptedError(MarioGameError):
    """Raised when a save file is malformed, unreadable, or fails schema checks."""


class SaveVersionMismatchError(MarioGameError):
    """Raised when a save file schema_version does not match the supported version."""


class EntityRegistryError(MarioGameError):
    """Raised when registering duplicate or resolving unknown entity/item types."""


class AudioAssetError(MarioGameError):
    """Raised when an audio track or SFX fails validation."""


class DomainInvariantError(MarioGameError):
    """Raised when an illegal domain state transition or invariant violation occurs."""


class AuthenticationError(MarioGameError):
    """Raised when sign-up, sign-in, or account validation fails."""

