"""Pygame keyboard adapter implementing IInputProvider."""

from __future__ import annotations

import pygame

from source.core.ports import IInputProvider, InputState


class PygameInputProvider(IInputProvider):
    """Maps Pygame keyboard state and edge transitions into InputState."""

    def __init__(self) -> None:
        self._prev_jump: bool = False
        self._prev_action: bool = False
        self._prev_pause: bool = False
        self._pending_pause: bool = False
        self._pending_jump: bool = False
        self._pending_action: bool = False

    def notify_event(self, event: pygame.event.Event) -> None:
        """Capture discrete KEYDOWN events for pause/jump/action reliability."""
        if event.type != pygame.KEYDOWN:
            return
        if event.key in (pygame.K_ESCAPE, pygame.K_p):
            self._pending_pause = True
        elif event.key in (pygame.K_SPACE, pygame.K_z, pygame.K_UP, pygame.K_w):
            self._pending_jump = True
        elif event.key in (pygame.K_x, pygame.K_f, pygame.K_LCTRL):
            self._pending_action = True

    def get_input(self) -> InputState:
        keys = pygame.key.get_pressed()
        left = bool(keys[pygame.K_LEFT] or keys[pygame.K_a])
        right = bool(keys[pygame.K_RIGHT] or keys[pygame.K_d])
        up = bool(keys[pygame.K_UP] or keys[pygame.K_w])
        down = bool(keys[pygame.K_DOWN] or keys[pygame.K_s])

        jump_held = bool(
            keys[pygame.K_SPACE]
            or keys[pygame.K_z]
            or keys[pygame.K_UP]
            or keys[pygame.K_w]
        )
        run_held = bool(keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT])
        action_held = bool(keys[pygame.K_x] or keys[pygame.K_f] or keys[pygame.K_LCTRL])
        pause_held = bool(keys[pygame.K_ESCAPE] or keys[pygame.K_p])

        jump_pressed = self._pending_jump or (jump_held and not self._prev_jump)
        action_pressed = self._pending_action or (action_held and not self._prev_action)
        pause_pressed = self._pending_pause or (pause_held and not self._prev_pause)

        self._prev_jump = jump_held
        self._prev_action = action_held
        self._prev_pause = pause_held
        self._pending_pause = False
        self._pending_jump = False
        self._pending_action = False

        return InputState(
            left=left,
            right=right,
            up=up,
            down=down,
            jump_held=jump_held,
            jump_pressed=jump_pressed,
            run_held=run_held,
            action_pressed=action_pressed,
            pause_pressed=pause_pressed,
        )
