"""Add persistent multiplayer rooms, achievements, missions and game events.

Revision ID: d9e2f4a6b810
Revises: f81c4e9d2a30
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "d9e2f4a6b810"
down_revision: Union[str, None] = "f81c4e9d2a30"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

room_status = sa.Enum("lobby", "active", "finished", "cancelled", "expired", name="roomstatus")


def upgrade() -> None:
    bind = op.get_bind()
    room_status.create(bind, checkfirst=True)
    op.create_table(
        "game_rooms",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(16), nullable=False),
        sa.Column("game_code", sa.String(50), nullable=False),
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("visibility", sa.String(16), nullable=False, server_default="group"),
        sa.Column("status", room_status, nullable=False, server_default="lobby"),
        sa.Column("owner_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("state", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("code", name="uq_game_rooms_code"),
    )
    for name, table, column in [
        ("ix_game_rooms_code", "game_rooms", "code"),
        ("ix_game_rooms_game_code", "game_rooms", "game_code"),
        ("ix_game_rooms_chat_id", "game_rooms", "chat_id"),
        ("ix_game_rooms_status", "game_rooms", "status"),
        ("ix_game_rooms_owner_user_id", "game_rooms", "owner_user_id"),
    ]:
        op.create_index(name, table, [column])

    op.create_table(
        "room_players",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("room_id", sa.Integer(), sa.ForeignKey("game_rooms.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("seat_no", sa.Integer(), nullable=False),
        sa.Column("role", sa.String(24), nullable=False, server_default="player"),
        sa.Column("joined_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("room_id", "user_id", name="uq_room_player"),
    )
    op.create_index("ix_room_players_room_id", "room_players", ["room_id"])
    op.create_index("ix_room_players_user_id", "room_players", ["user_id"])

    op.create_table(
        "achievements",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("xp_reward", sa.Integer(), nullable=False, server_default="0"),
        sa.UniqueConstraint("code", name="uq_achievements_code"),
    )
    op.create_index("ix_achievements_code", "achievements", ["code"])
    op.bulk_insert(
        sa.table("achievements",
            sa.column("code", sa.String), sa.column("title", sa.String),
            sa.column("description", sa.Text), sa.column("xp_reward", sa.Integer)),
        [
            {"code": "first_game", "title": "First Steps", "description": "Finish your first game.", "xp_reward": 25},
            {"code": "first_win", "title": "Winner", "description": "Win your first game.", "xp_reward": 50},
            {"code": "games_10", "title": "Regular", "description": "Finish 10 games.", "xp_reward": 75},
            {"code": "games_100", "title": "Veteran", "description": "Finish 100 games.", "xp_reward": 250},
            {"code": "wins_10", "title": "On a Roll", "description": "Win 10 games.", "xp_reward": 150},
            {"code": "streak_5", "title": "Unstoppable", "description": "Reach a five-win streak.", "xp_reward": 200},
        ],
    )

    op.create_table(
        "user_achievements",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("achievement_id", sa.Integer(), sa.ForeignKey("achievements.id"), nullable=False),
        sa.Column("unlocked_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "achievement_id", name="uq_user_achievement"),
    )
    op.create_index("ix_user_achievements_user_id", "user_achievements", ["user_id"])
    op.create_index("ix_user_achievements_achievement_id", "user_achievements", ["achievement_id"])

    op.create_table(
        "mission_progress",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("mission_code", sa.String(64), nullable=False),
        sa.Column("period_key", sa.String(16), nullable=False),
        sa.Column("progress", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("claimed_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("user_id", "mission_code", "period_key", name="uq_user_mission_period"),
    )
    op.create_index("ix_mission_progress_user_id", "mission_progress", ["user_id"])
    op.create_index("ix_mission_progress_mission_code", "mission_progress", ["mission_code"])

    op.create_table(
        "game_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("room_id", sa.Integer(), sa.ForeignKey("game_rooms.id"), nullable=True),
        sa.Column("session_id", sa.Integer(), sa.ForeignKey("game_sessions.id"), nullable=True),
        sa.Column("actor_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("event_type", sa.String(64), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_game_events_room_id", "game_events", ["room_id"])
    op.create_index("ix_game_events_session_id", "game_events", ["session_id"])
    op.create_index("ix_game_events_actor_user_id", "game_events", ["actor_user_id"])
    op.create_index("ix_game_events_event_type", "game_events", ["event_type"])


def downgrade() -> None:
    for name, table in [
        ("ix_game_events_event_type", "game_events"),
        ("ix_game_events_actor_user_id", "game_events"),
        ("ix_game_events_session_id", "game_events"),
        ("ix_game_events_room_id", "game_events"),
        ("ix_mission_progress_mission_code", "mission_progress"),
        ("ix_mission_progress_user_id", "mission_progress"),
        ("ix_user_achievements_achievement_id", "user_achievements"),
        ("ix_user_achievements_user_id", "user_achievements"),
        ("ix_achievements_code", "achievements"),
        ("ix_room_players_user_id", "room_players"),
        ("ix_room_players_room_id", "room_players"),
        ("ix_game_rooms_owner_user_id", "game_rooms"),
        ("ix_game_rooms_status", "game_rooms"),
        ("ix_game_rooms_chat_id", "game_rooms"),
        ("ix_game_rooms_game_code", "game_rooms"),
        ("ix_game_rooms_code", "game_rooms"),
    ]:
        op.drop_index(name, table_name=table)
    op.drop_table("game_events")
    op.drop_table("mission_progress")
    op.drop_table("user_achievements")
    op.drop_table("achievements")
    op.drop_table("room_players")
    op.drop_table("game_rooms")
    room_status.drop(op.get_bind(), checkfirst=True)
