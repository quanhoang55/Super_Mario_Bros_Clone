"""Integration tests for Sign Up / Sign In, Guest Mode isolation, and Leaderboard UI."""

from __future__ import annotations

from pathlib import Path

import pygame

from source.app.bootstrap import create_app
from source.app.states.screens import AuthState, LeaderboardState, TitleMenuState, VictoryState
from source.infra.account_repository import JsonAccountRepository
from source.infra.highscore_repository import HighScoreRepository


def _type_text(state: AuthState, ctx: object, text: str) -> None:
    for ch in text:
        state.handle_event(
            ctx,  # type: ignore[arg-type]
            pygame.event.Event(pygame.KEYDOWN, key=ord(ch), unicode=ch),
        )


def test_guest_mode_does_not_save_to_leaderboard_while_signed_in_auto_saves(
    tmp_path: Path,
) -> None:
    app = create_app(start_playing=False)
    try:
        app.ctx.account_repo = JsonAccountRepository(file_path=tmp_path / "users.json")
        app.ctx.highscore_repo = HighScoreRepository(file_path=tmp_path / "highscores.json")

        # 1. Default state is Guest Mode
        assert app.ctx.is_guest is True
        app.ctx.session.start_level("level_1", "campaign")
        app.ctx.session.player.add_score(1600)
        app.ctx.session.trigger_victory("flagpole")
        app.ctx.set_state(VictoryState())

        # Guest score MUST NOT persist to user leaderboard or mode board
        assert app.ctx.account_repo.get_leaderboard() == []
        assert app.ctx.highscore_repo.get_top_scores("campaign") == []

        # 2. Sign Up via AuthState UI
        auth = AuthState(initial_mode="signup")
        app.ctx.set_state(auth)
        _type_text(auth, app.ctx, "toad_king")
        auth.handle_event(app.ctx, pygame.event.Event(pygame.KEYDOWN, key=pygame.K_DOWN))
        _type_text(auth, app.ctx, "pass1234")
        auth.handle_event(app.ctx, pygame.event.Event(pygame.KEYDOWN, key=pygame.K_DOWN))
        _type_text(auth, app.ctx, "pass1234")
        auth.handle_event(app.ctx, pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))

        assert isinstance(app.ctx.active_state, TitleMenuState)
        assert app.ctx.is_guest is False
        assert app.ctx.current_username == "toad_king"

        # 3. Play level 1 & level 2 and verify summed high score auto-saves
        app.ctx.session.start_level("level_1", "campaign")
        app.ctx.session.player.add_score(1400)
        app.ctx.session.trigger_victory("flagpole")
        app.ctx.set_state(VictoryState())

        app.ctx.session.start_level("level_2", "campaign", preserve_player_stats=True)
        app.ctx.session.player.add_score(2100)
        app.ctx.session.trigger_victory("flagpole")
        app.ctx.set_state(VictoryState())

        board = app.ctx.account_repo.get_leaderboard()
        assert len(board) == 1
        assert board[0].username == "toad_king"
        # level_1 score includes time bonus; level_2 score also includes time bonus
        assert board[0].levels_completed == 2
        assert board[0].total_score == sum(board[0].level_scores.values())
        assert board[0].total_score >= 3500

        # Render LeaderboardState cleanly without errors
        lb = LeaderboardState()
        app.ctx.set_state(lb)
        lb.render(app.ctx, app.ctx.screen)

        # 4. Sign out back to Guest Mode and verify guest clear does not alter saved total
        prev_total = board[0].total_score
        app.ctx.sign_out()
        assert app.ctx.is_guest is True
        app.ctx.session.start_level("level_3", "campaign")
        app.ctx.session.player.add_score(9999)
        app.ctx.session.trigger_victory("flagpole")
        app.ctx.set_state(VictoryState())

        board_after = app.ctx.account_repo.get_leaderboard()
        assert board_after[0].total_score == prev_total
    finally:
        pygame.quit()
