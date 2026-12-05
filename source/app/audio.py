"""Pygame mixer audio adapter implementing IAudioService with silent dummy fallback."""

from __future__ import annotations

from pathlib import Path

import pygame

from source.core.ports import IAudioService

DEFAULT_AUDIO_DIR = Path(__file__).resolve().parents[2] / "resources" / "audio"


class PygameAudioService(IAudioService):
    """Plays BGM and >= 6 SFX via pygame.mixer, degrading silently if audio is unavailable."""

    SFX_FILES = {
        "jump": "jump.wav",
        "stomp": "stomp.wav",
        "powerup": "powerup.wav",
        "powerdown": "powerdown.wav",
        "fireball": "fireball.wav",
        "bowser_roar": "bowser_roar.wav",
    }

    BGM_FILES = {
        "overworld": "overworld.wav",
        "underground": "underground.wav",
        "castle": "castle.wav",
        "boss": "boss.wav",
    }

    def __init__(
        self,
        audio_dir: Path | None = None,
        music_volume: float = 0.7,
        sfx_volume: float = 0.85,
    ) -> None:
        self.audio_dir = audio_dir or DEFAULT_AUDIO_DIR
        self._music_volume = max(0.0, min(1.0, music_volume))
        self._sfx_volume = max(0.0, min(1.0, sfx_volume))
        self._enabled = False
        self._sfx_cache: dict[str, pygame.mixer.Sound] = {}
        self._current_bgm: str | None = None
        self._init_mixer()

    def _init_mixer(self) -> None:
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
            self._enabled = True
            pygame.mixer.music.set_volume(self._music_volume)
            self._preload_sfx()
        except pygame.error:
            self._enabled = False

    def _preload_sfx(self) -> None:
        if not self._enabled:
            return
        for name, filename in self.SFX_FILES.items():
            path = self.audio_dir / filename
            if path.exists():
                try:
                    snd = pygame.mixer.Sound(str(path))
                    snd.set_volume(self._sfx_volume)
                    self._sfx_cache[name] = snd
                except pygame.error:
                    continue

    @property
    def is_enabled(self) -> bool:
        return self._enabled

    def play_bgm(self, track: str) -> None:
        if track == self._current_bgm:
            return
        self._current_bgm = track
        if not self._enabled:
            return
        filename = self.BGM_FILES.get(track)
        if not filename:
            return
        path = self.audio_dir / filename
        if not path.exists():
            return
        try:
            pygame.mixer.music.load(str(path))
            pygame.mixer.music.set_volume(self._music_volume)
            pygame.mixer.music.play(-1)
        except pygame.error:
            self._enabled = False

    def stop_bgm(self) -> None:
        self._current_bgm = None
        if not self._enabled:
            return
        try:
            pygame.mixer.music.stop()
        except pygame.error:
            self._enabled = False

    def play_sfx(self, name: str) -> None:
        if not self._enabled:
            return
        snd = self._sfx_cache.get(name)
        if snd is None:
            return
        try:
            snd.set_volume(self._sfx_volume)
            snd.play()
        except pygame.error:
            self._enabled = False

    def set_music_volume(self, volume: float) -> None:
        self._music_volume = max(0.0, min(1.0, float(volume)))
        if self._enabled:
            try:
                pygame.mixer.music.set_volume(self._music_volume)
            except pygame.error:
                self._enabled = False

    def set_sfx_volume(self, volume: float) -> None:
        self._sfx_volume = max(0.0, min(1.0, float(volume)))
        for snd in self._sfx_cache.values():
            try:
                snd.set_volume(self._sfx_volume)
            except pygame.error:
                self._enabled = False
