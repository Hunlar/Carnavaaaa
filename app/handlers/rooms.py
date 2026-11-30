"""Telegram entry points for creating and joining persistent rooms."""
from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from app.services.rooms import create_room, get_room, join_room, leave_room, start_room
from app.games.common.room_rules import ROOM_RULES
from app.services.users import upsert_user

router = Router(name="rooms")


@router.message(Command("room"))
async def room_command(message: Message) -> None:
    if not message.from_user:
        return
    parts = (message.text or "").split(maxsplit=2)
    if len(parts) < 2:
        await message.answer("Kullanım: /room <oyun_kodu> [private|group]\nÖrnek: /room uno group")
        return
    game_code = parts[1].lower()
    if game_code not in ROOM_RULES:
        await message.answer("Bu oyun için oda desteği henüz etkin değil. Desteklenenler: " + ", ".join(sorted(ROOM_RULES)))
        return
    visibility = parts[2].lower() if len(parts) > 2 else ("group" if message.chat.type in {"group", "supergroup"} else "private")
    if visibility == "private" and message.chat.type != "private":
        await message.answer("Özel oda oluşturmak için botla özel sohbetten /room komutunu kullan.")
        return
    user = await upsert_user(message.from_user)
    try:
        room = await create_room(user.id, message.chat.id, game_code, visibility)
    except ValueError:
        await message.answer("Oda türü private veya group olmalı.")
        return
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Odaya katıl", callback_data=f"room:join:{room.code}")],
        [InlineKeyboardButton(text="▶️ Başlat", callback_data=f"room:start:{room.id}")],
    ])
    await message.answer(
        f"🐧 <b>Puffin oyun odası</b>\nOyun: <b>{game_code}</b>\nOda kodu: <code>{room.code}</code>\n"
        "Oyuncular katıldıktan sonra oda sahibi başlatabilir.",
        reply_markup=keyboard,
    )


@router.callback_query(F.data.startswith("room:join:"))
async def room_join_callback(callback: CallbackQuery) -> None:
    if not callback.from_user:
        return
    user = await upsert_user(callback.from_user)
    code = callback.data.rsplit(":", 1)[-1]
    room, status = await join_room(code, user.id)
    messages = {
        "not_found": "Oda bulunamadı.", "not_open": "Oda artık katılıma açık değil.",
        "expired": "Odanın süresi dolmuş.", "already_joined": "Bu odadasın.",
        "full": "Oda dolu.", "joined": "Odaya katıldın.",
    }
    await callback.answer(messages.get(status, status), show_alert=status != "joined")


@router.callback_query(F.data.startswith("room:start:"))
async def room_start_callback(callback: CallbackQuery) -> None:
    if not callback.from_user:
        return
    user = await upsert_user(callback.from_user)
    room_id = int(callback.data.rsplit(":", 1)[-1])
    room, status = await start_room(room_id, user.id)
    messages = {
        "not_found": "Oda bulunamadı.", "not_owner": "Yalnızca oda sahibi başlatabilir.",
        "not_open": "Oda başlatılamıyor.", "not_enough_players": "Bu oyun için yeterli oyuncu yok.",
        "started": "Oda başlatıldı.",
    }
    await callback.answer(messages.get(status, status), show_alert=status != "started")


@router.message(Command("joinroom"))
async def join_room_command(message: Message) -> None:
    if not message.from_user:
        return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) != 2:
        await message.answer("Kullanım: /joinroom ODA_KODU")
        return
    user = await upsert_user(message.from_user)
    room, status = await join_room(parts[1].strip(), user.id)
    messages = {
        "not_found": "Oda bulunamadı.", "not_open": "Oda artık katılıma açık değil.",
        "expired": "Odanın süresi dolmuş.", "already_joined": "Zaten bu odadasın.",
        "full": "Oda dolu.", "joined": "Odaya başarıyla katıldın.",
    }
    await message.answer(messages.get(status, status))


@router.message(Command("leaveroom"))
async def leave_room_command(message: Message) -> None:
    if not message.from_user:
        return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) != 2:
        await message.answer("Kullanım: /leaveroom ODA_KODU")
        return
    room = await get_room(parts[1].strip())
    if room is None:
        await message.answer("Oda bulunamadı.")
        return
    user = await upsert_user(message.from_user)
    _, status = await leave_room(room.id, user.id)
    labels = {"left": "Odadan ayrıldın.", "not_member": "Bu odanın oyuncusu değilsin.",
              "already_started": "Oyun başladıktan sonra odadan ayrılamazsın.",
              "not_found": "Oda bulunamadı."}
    await message.answer(labels.get(status, status))
