"""Polymorphic MarioRuleEngine (zero isinstance/type branching)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from source.core.entities.base import Direction, EnemyState
from source.core.entities.items import ItemEntity
from source.core.entities.player import PlayerEntity
from source.core.entities.projectiles import FireStick, ProjectileEntity
from source.core.entities.registry import create_item
from source.core.level import TileType
from source.core.math2d import Vector2D
from source.core.ports import InputState

if TYPE_CHECKING:
    from source.core.entities.enemy import EnemyEntity
    from source.core.rules.session import GameSession


class MarioRuleEngine:
    """Resolves gameplay interactions strictly through polymorphic entity methods."""

    def resolve_player_enemy_collision(
        self,
        player: PlayerEntity,
        enemy: EnemyEntity,
        session: GameSession,
        dt: float,
    ) -> None:
        if player.is_dead or not enemy.active:
            return
        if enemy.state in (EnemyState.DYING, EnemyState.DEAD):
            return
        if not player.aabb.intersects(enemy.aabb):
            return

        if player.is_star_invincible:
            pts = enemy.on_star_touch(player, session)
            player.add_score(pts)
            return

        # Compute whether player descended from above onto the enemy
        prev_bottom = player.aabb.bottom - player.velocity.y * dt
        stomp_contact = player.velocity.y >= 0.0 and prev_bottom <= enemy.aabb.top + 14.0

        if enemy.is_kickable():
            if stomp_contact and enemy.can_be_stomped():
                pts = enemy.on_stomp(player, session)
                player.add_score(pts)
                player.velocity = player.velocity.with_y(-player.stomp_bounce)
                player.on_ground = False
                return
            kick_dir = (
                Direction.RIGHT if player.aabb.center_x < enemy.aabb.center_x else Direction.LEFT
            )
            pts = enemy.on_kick(player, kick_dir, session)
            player.add_score(pts)
            # Nudge player slightly clear of kicked object to avoid instant self-hit
            player.invincible_timer = max(player.invincible_timer, 0.12)
            return

        if stomp_contact:
            if enemy.can_be_stomped():
                pts = enemy.on_stomp(player, session)
                player.add_score(pts)
                player.velocity = player.velocity.with_y(-player.stomp_bounce)
                player.on_ground = False
                return
            if enemy.hurts_player_on_top():
                player.take_hit()
                return

        if enemy.hurts_player_on_side():
            player.take_hit()

    def resolve_enemy_enemy_collision(
        self,
        enemy_a: EnemyEntity,
        enemy_b: EnemyEntity,
        session: GameSession,
    ) -> None:
        if not enemy_a.active or not enemy_b.active:
            return
        if enemy_a.entity_id == enemy_b.entity_id:
            return
        if enemy_a.state in (EnemyState.DYING, EnemyState.DEAD):
            return
        if enemy_b.state in (EnemyState.DYING, EnemyState.DEAD):
            return
        if not enemy_a.aabb.intersects(enemy_b.aabb):
            return

        if enemy_a.is_sliding_hazard():
            pts = enemy_b.on_hit_by_sliding_object(enemy_a, session)
            session.player.add_score(pts)
            if enemy_b.is_frozen_block() or enemy_b.is_sliding_hazard():
                enemy_a.active = False
                enemy_a.state = EnemyState.DEAD
            return

        if enemy_b.is_sliding_hazard():
            pts = enemy_a.on_hit_by_sliding_object(enemy_b, session)
            session.player.add_score(pts)
            if enemy_a.is_frozen_block() or enemy_a.is_sliding_hazard():
                enemy_b.active = False
                enemy_b.state = EnemyState.DEAD
            return

        # Standard patrol enemies reverse away from each other on contact
        if enemy_a.state == EnemyState.PATROL and enemy_b.state == EnemyState.PATROL:
            enemy_a.reverse_direction()
            enemy_b.reverse_direction()

    def resolve_projectile_enemy_collision(
        self,
        projectile: ProjectileEntity,
        enemy: EnemyEntity,
        session: GameSession,
    ) -> None:
        if not projectile.active or not enemy.active:
            return
        if enemy.state in (EnemyState.DYING, EnemyState.DEAD):
            return
        if not projectile.is_player_owned:
            return
        if not projectile.aabb.intersects(enemy.aabb):
            return

        pts = projectile.apply_to_enemy(enemy, session)
        session.player.add_score(pts)

    def resolve_projectile_projectile_collision(
        self,
        proj_a: ProjectileEntity,
        proj_b: ProjectileEntity,
        session: GameSession,
    ) -> None:
        if not proj_a.active or not proj_b.active:
            return
        if proj_a.entity_id == proj_b.entity_id:
            return
        if proj_a.aabb.intersects(proj_b.aabb):
            proj_a.collide_with_projectile(proj_b, session)

    def resolve_projectile_player_collision(
        self,
        projectile: ProjectileEntity,
        player: PlayerEntity,
        session: GameSession,
    ) -> None:
        if not projectile.active or player.is_dead or projectile.is_player_owned:
            return
        if projectile.aabb.intersects(player.aabb):
            projectile.apply_to_player(player, session)

    def resolve_player_item_collision(
        self,
        player: PlayerEntity,
        item: ItemEntity,
        session: GameSession,
    ) -> None:
        if not item.active or not player.can_collect_items():
            return
        if player.aabb.intersects(item.aabb):
            item.effect.apply(player, session)
            item.active = False

    def resolve_block_bump(
        self,
        player: PlayerEntity,
        tx: int,
        ty: int,
        session: GameSession,
    ) -> None:
        tile_map = session.level.tile_map
        outcome, item_type = tile_map.trigger_block(tx, ty, player.can_break_bricks())
        ts = float(tile_map.tile_size)
        if outcome == "coin":
            rolled = player.collect_coin(1)
            player.add_score(200)
            session.audio.play_sfx("powerup" if rolled else "stomp")
            session.emit_event("coin_collected", {"tx": tx, "ty": ty, "one_up": rolled})
        elif outcome == "item" and item_type is not None:
            spawn_pos = Vector2D(tx * ts + 3.0, (ty - 1) * ts)
            item = create_item(item_type, spawn_pos)
            session.spawn_item(item)
            session.audio.play_sfx("powerup")
            session.emit_event("item_spawned", {"item_type": item_type, "tx": tx, "ty": ty})
        elif outcome == "broken":
            player.add_score(50)
            session.audio.play_sfx("stomp")
            session.emit_event("brick_broken", {"x": tx * ts, "y": ty * ts})

    def resolve_level_hazards_and_goals(
        self,
        player: PlayerEntity,
        fire_sticks: list[FireStick],
        inp: InputState,
        session: GameSession,
    ) -> None:
        if player.is_dead:
            return

        level = session.level
        tile_map = level.tile_map
        p_box = player.aabb

        # Pit fall check
        if p_box.top > tile_map.pixel_height + 24.0:
            player.kill_instantly()
            session.audio.play_sfx("powerdown")
            return

        # Lava tile contact
        ts = tile_map.tile_size
        min_tx = max(0, int(p_box.left // ts))
        max_tx = min(tile_map.width - 1, int(p_box.right // ts))
        min_ty = max(0, int(p_box.top // ts))
        max_ty = min(tile_map.height - 1, int(p_box.bottom // ts))
        for ty in range(min_ty, max_ty + 1):
            for tx in range(min_tx, max_tx + 1):
                if tile_map.get_tile(tx, ty) == TileType.LAVA and p_box.intersects(
                    tile_map.tile_aabb(tx, ty)
                ):
                    player.kill_instantly()
                    session.audio.play_sfx("powerdown")
                    return

        # Rotating FireSticks
        for stick in fire_sticks:
            if stick.intersects_aabb(p_box):
                player.take_hit()
                break

        # Checkpoints
        for cp in level.checkpoints:
            if not cp.reached and p_box.right >= cp.x:
                session.activate_checkpoint(cp)

        # Warp Pipes
        for warp in level.warp_zones:
            if (not warp.requires_down or inp.down) and (
                abs(p_box.center_x - warp.entry_x) < 24.0
                and abs(p_box.bottom - warp.entry_y) < 18.0
            ):
                player.position = Vector2D(warp.dest_x, warp.dest_y)
                player.velocity = Vector2D(0.0, 0.0)
                session.emit_event("warp_used", {"x": warp.dest_x, "y": warp.dest_y})
                break

        # Flagpole goal
        if level.flagpole_x is not None and p_box.right >= level.flagpole_x:
            session.trigger_victory("flagpole")
            return

        # Bowser Axe Switch goal
        if level.axe_aabb is not None and p_box.intersects(level.axe_aabb):
            tile_map.collapse_bridge()
            for enemy in session.enemies:
                pts = enemy.on_bridge_collapse(session)
                player.add_score(pts)
            session.trigger_victory("axe")
