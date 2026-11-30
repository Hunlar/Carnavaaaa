"""Persistent multiplayer room service shared by private chats and groups."""
from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.db.models import GameEvent, GameRoom, RoomPlayer, RoomStatus
from app.db.session import SessionLocal
from app.games.common.room_rules import get_room_rules
from app.services.redis_client import room_lock

ROOM_TTL_HOURS = 12


def _new_code() -> str:
    return secrets.token_urlsafe(6).replace("-", "").replace("_", "")[:10].upper()


async def create_room(owner_user_id: int, chat_id: int, game_code: str, visibility: str = "group") -> GameRoom:
    if visibility not in {"private", "group"}:
        raise ValueError("visibility must be private or group")
    async with SessionLocal() as db:
        room = GameRoom(
            code=_new_code(), game_code=game_code, owner_user_id=owner_user_id,
            chat_id=chat_id, visibility=visibility, status=RoomStatus.lobby,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=ROOM_TTL_HOURS),
            state={},
        )
        db.add(room)
        await db.flush()
        db.add(RoomPlayer(room_id=room.id, user_id=owner_user_id, seat_no=1, role="owner"))
        db.add(GameEvent(room_id=room.id, actor_user_id=owner_user_id, event_type="room_created", payload={"game_code": game_code, "visibility": visibility}))
        await db.commit()
        await db.refresh(room)
        return room


async def _join_room_locked(code: str, user_id: int) -> tuple[GameRoom | None, str]:
    async with SessionLocal() as db:
        result = await db.execute(
            select(GameRoom).where(GameRoom.code == code.upper()).with_for_update()
            .options(selectinload(GameRoom.players))
        )
        room = result.scalar_one_or_none()
        if room is None:
            return None, "not_found"
        if room.status != RoomStatus.lobby:
            return room, "not_open"
        if room.expires_at and room.expires_at < datetime.now(timezone.utc):
            room.status = RoomStatus.expired
            await db.commit()
            return room, "expired"
        if any(p.user_id == user_id for p in room.players):
            return room, "already_joined"
        rules = get_room_rules(room.game_code)
        if not rules.can_join(len(room.players)):
            return room, "full"
        db.add(RoomPlayer(room_id=room.id, user_id=user_id, seat_no=len(room.players) + 1, role="player"))
        db.add(GameEvent(room_id=room.id, actor_user_id=user_id, event_type="player_joined", payload={}))
        await db.commit()
        await db.refresh(room)
        return room, "joined"



async def join_room(code: str, user_id: int) -> tuple[GameRoom | None, str]:
    async with room_lock(f"join:{code.upper()}") as acquired:
        if not acquired:
            return None, "busy"
        return await _join_room_locked(code, user_id)


async def leave_room(room_id: int, user_id: int) -> tuple[GameRoom | None, str]:
    async with SessionLocal() as db:
        room = (await db.execute(select(GameRoom).where(GameRoom.id == room_id).with_for_update()
                                 .options(selectinload(GameRoom.players)))).scalar_one_or_none()
        if room is None:
            return None, "not_found"
        if room.status != RoomStatus.lobby:
            return room, "already_started"
        player = next((p for p in room.players if p.user_id == user_id), None)
        if player is None:
            return room, "not_member"
        await db.delete(player)
        db.add(GameEvent(room_id=room.id, actor_user_id=user_id, event_type="player_left", payload={}))
        await db.flush()
        remaining = sorted((p for p in room.players if p.user_id != user_id), key=lambda p: p.seat_no)
        if not remaining:
            room.status = RoomStatus.cancelled
        else:
            for index, p in enumerate(remaining, 1):
                p.seat_no = index
            if room.owner_user_id == user_id:
                room.owner_user_id = remaining[0].user_id
                remaining[0].role = "owner"
        await db.commit()
        return room, "left"


async def _start_room_locked(room_id: int, requester_user_id: int) -> tuple[GameRoom | None, str]:
    async with SessionLocal() as db:
        room = (await db.execute(select(GameRoom).where(GameRoom.id == room_id).with_for_update()
                                 .options(selectinload(GameRoom.players)))).scalar_one_or_none()
        if room is None:
            return None, "not_found"
        if room.owner_user_id != requester_user_id:
            return room, "not_owner"
        if room.status != RoomStatus.lobby:
            return room, "not_open"
        rules = get_room_rules(room.game_code)
        if not rules.can_start(len(room.players)):
            return room, "not_enough_players"
        room.status = RoomStatus.active
        db.add(GameEvent(room_id=room.id, actor_user_id=requester_user_id, event_type="room_started", payload={"players": len(room.players)}))
        room.started_at = datetime.now(timezone.utc)
        await db.commit()
        # Keep the selectin-loaded player collection available after the session closes.
        return room, "started"



async def start_room(room_id: int, requester_user_id: int) -> tuple[GameRoom | None, str]:
    async with room_lock(f"start:{room_id}") as acquired:
        if not acquired:
            return None, "busy"
        return await _start_room_locked(room_id, requester_user_id)


async def get_room(code: str) -> GameRoom | None:
    async with SessionLocal() as db:
        result = await db.execute(select(GameRoom).where(GameRoom.code == code.upper())
                                  .options(selectinload(GameRoom.players)))
        return result.scalar_one_or_none()


async def expire_rooms() -> int:
    async with SessionLocal() as db:
        result = await db.execute(select(GameRoom).where(
            GameRoom.status.in_([RoomStatus.lobby, RoomStatus.active]),
            GameRoom.expires_at < datetime.now(timezone.utc),
        ))
        rooms = result.scalars().all()
        for room in rooms:
            room.status = RoomStatus.expired
            db.add(GameEvent(room_id=room.id, event_type="room_expired", payload={}))
        if rooms:
            await db.commit()
        return len(rooms)


async def get_room_by_id(room_id: int) -> GameRoom | None:
    async with SessionLocal() as db:
        result = await db.execute(select(GameRoom).where(GameRoom.id == room_id)
                                  .options(selectinload(GameRoom.players)))
        return result.scalar_one_or_none()


async def update_room_state(room_id: int, state: dict) -> GameRoom | None:
    async with SessionLocal() as db:
        room = (await db.execute(select(GameRoom).where(GameRoom.id == room_id).with_for_update())).scalar_one_or_none()
        if room is None or room.status != RoomStatus.active:
            return None
        room.state = state
        await db.commit()
        await db.refresh(room)
        return room


async def finish_room(room_id: int, state: dict) -> GameRoom | None:
    async with SessionLocal() as db:
        room = (await db.execute(select(GameRoom).where(GameRoom.id == room_id).with_for_update())).scalar_one_or_none()
        if room is None:
            return None
        room.state = state
        room.status = RoomStatus.finished
        db.add(GameEvent(room_id=room.id, event_type="room_finished", payload={"winner": state.get("winner")}))
        await db.commit()
        await db.refresh(room)
        return room


async def kick_room_player(room_id: int, owner_user_id: int, target_user_id: int) -> tuple[GameRoom | None, str]:
    async with SessionLocal() as db:
        room = (await db.execute(select(GameRoom).where(GameRoom.id == room_id).with_for_update()
                                 .options(selectinload(GameRoom.players)))).scalar_one_or_none()
        if room is None:
            return None, "not_found"
        if room.owner_user_id != owner_user_id:
            return room, "not_owner"
        if room.status != RoomStatus.lobby:
            return room, "already_started"
        if target_user_id == owner_user_id:
            return room, "cannot_kick_owner"
        player = next((p for p in room.players if p.user_id == target_user_id), None)
        if player is None:
            return room, "not_member"
        await db.delete(player)
        db.add(GameEvent(room_id=room.id, actor_user_id=owner_user_id,
                         event_type="player_kicked", payload={"target_user_id": target_user_id}))
        await db.flush()
        remaining = sorted((p for p in room.players if p.user_id != target_user_id), key=lambda p: p.seat_no)
        for index, p in enumerate(remaining, 1):
            p.seat_no = index
        await db.commit()
        return room, "kicked"
