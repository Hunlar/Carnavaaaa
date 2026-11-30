"""Telegram entry points for creating and joining persistent rooms."""
from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from app.services.rooms import create_room, get_room, get_room_by_id, join_room, kick_room_player, leave_room, start_room
from app.games.uno.game import new_game as new_uno_game
from app.handlers.uno import launch_uno_room
from app.games.codenames.game import new_game as new_codenames_game
from app.handlers.codenames import launch_codenames
from app.games.taboo.game import new_game as new_taboo_game
from app.handlers.taboo import launch_taboo
from app.games.quiz.game import new_game as new_quiz_game
from app.handlers.quiz import launch_quiz
from app.games.wordchain.game import new_game as new_wordchain_game
from app.handlers.wordchain import launch_wordchain
from app.games.common.room_rules import PLAYABLE_ROOM_GAMES, ROOM_RULES
from app.services.users import upsert_user

router = Router(name="rooms")


@router.message(Command("room"))
async def room_command(message: Message) -> None:
    if not message.from_user:
        return
    parts = (message.text or "").split(maxsplit=2)
    if len(parts) < 2:
        await message.answer("Kullanım: /room oyun_kodu [private|group]\nÖrnek: /room uno group")
        return
    game_code = parts[1].lower()
    if game_code not in PLAYABLE_ROOM_GAMES:
        await message.answer("Oda sistemi şu anda UNO, Tabu, Codenames, Quiz ve Kelime Zinciri oyunlarını destekliyor.")
        return
    visibility = parts[2].lower() if len(parts) > 2 else ("group" if message.chat.type in {"group", "supergroup"} else "private")
    if visibility == "private" and message.chat.type != "private":
        await message.answer("Özel oda oluşturmak için botla özel sohbetten /room komutunu kullan.")
        return
    if visibility == "group" and message.chat.type == "private":
        await message.answer("Grup odasını oluşturmak için /room komutunu doğrudan Telegram grubunda kullan.")
        return
    if game_code in {"taboo", "codenames", "quiz", "wordchain"} and message.chat.type not in {"group", "supergroup"}:
        await message.answer("Tabu ve Codenames ortak oyun tahtası gerektirir; bu oyunları Telegram grubunda başlat. Özel sohbette UNO oynayabilirsin.")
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
        f"🐧 *Puffin oyun odası*\nOyun: *{game_code}*\nOda kodu: `{room.code}`\n"
        "Oyuncular katıldıktan sonra oda sahibi başlatabilir.",
        reply_markup=keyboard,
    )


@router.callback_query(F.data.startswith("room:join:"))
async def room_join_callback(callback: CallbackQuery) -> None:
    if not callback.from_user:
        return
    code = callback.data.rsplit(":", 1)[-1]
    target_room = await get_room(code)
    if target_room is None:
        await callback.answer("Oda bulunamadı.", show_alert=True)
        return
    if callback.message is not None:
        if target_room.visibility == "group" and (
            callback.message.chat.type not in {"group", "supergroup"}
            or callback.message.chat.id != target_room.chat_id
        ):
            await callback.answer("Bu gruba ait oda bağlantısını yalnızca ilgili grupta kullanabilirsin.", show_alert=True)
            return
        if target_room.visibility == "private" and callback.message.chat.type != "private":
            await callback.answer("Bu özel odaya yalnızca botla özel sohbetten katılabilirsin.", show_alert=True)
            return
    user = await upsert_user(callback.from_user)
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
    pending_room = await get_room_by_id(room_id)
    if pending_room is None:
        await callback.answer("Oda bulunamadı.", show_alert=True)
        return
    if pending_room.game_code not in {"uno", "codenames", "taboo", "quiz", "wordchain"}:
        await callback.answer("Bu oyunun Telegram oyun arayüzü henüz tamamlanmadı.", show_alert=True)
        return
    room, status = await start_room(room_id, user.id)
    if status == "started" and room is not None and callback.message is not None:
        if room.game_code == "uno":
            state = new_uno_game([player.user_id for player in room.players])
            await launch_uno_room(callback.bot, room, state, callback.message.message_id)
        elif room.game_code == "codenames":
            state = new_codenames_game()
            await launch_codenames(callback.bot, room, state, callback.message.message_id)
        elif room.game_code == "taboo":
            state = new_taboo_game([player.user_id for player in room.players])
            await launch_taboo(callback.bot, room, state, callback.message.message_id)
        elif room.game_code == "quiz":
            state = new_quiz_game([player.user_id for player in room.players], room.owner_user_id)
            await launch_quiz(callback.bot, room, state, callback.message.message_id)
        elif room.game_code == "wordchain":
            state = new_wordchain_game([player.user_id for player in room.players])
            state["owner_user_id"] = room.owner_user_id
            await launch_wordchain(callback.bot, room, state, callback.message.message_id)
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
    target_room = await get_room(parts[1].strip())
    if target_room is None:
        await message.answer("Oda bulunamadı.")
        return
    if target_room.visibility == "group" and (message.chat.type not in {"group", "supergroup"} or message.chat.id != target_room.chat_id):
        await message.answer("Bu grup odasına yalnızca odanın bulunduğu Telegram grubundan katılabilirsin.")
        return
    if target_room.visibility == "private" and message.chat.type != "private":
        await message.answer("Bu özel odaya botla özel sohbetten katılabilirsin.")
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


@router.message(Command("party"))
async def party_menu(message: Message) -> None:
    choices = [[InlineKeyboardButton(text="🃏 UNO", callback_data="party:create:uno")]]
    if message.chat.type in {"group", "supergroup"}:
        choices.extend([
            [InlineKeyboardButton(text="🤐 Tabu", callback_data="party:create:taboo")],
            [InlineKeyboardButton(text="🕵️ Codenames", callback_data="party:create:codenames")],
            [InlineKeyboardButton(text="🧠 Quiz", callback_data="party:create:quiz")],
            [InlineKeyboardButton(text="🔤 Kelime Zinciri", callback_data="party:create:wordchain")],
        ])
    keyboard = InlineKeyboardMarkup(inline_keyboard=choices)
    await message.answer("🐧 *Puffin Parti Oyunları*\nOynamak istediğin oyunu seç:", reply_markup=keyboard)


@router.callback_query(F.data.startswith("party:create:"))
async def party_create_callback(callback: CallbackQuery) -> None:
    if not callback.from_user or callback.message is None:
        return
    game_code = callback.data.rsplit(":", 1)[-1]
    visibility = "group" if callback.message.chat.type in {"group", "supergroup"} else "private"
    if visibility == "private" and game_code != "uno":
        await callback.answer("Tabu ve Codenames gruplarda oynanır; özel sohbette UNO seçebilirsin.", show_alert=True)
        return
    user = await upsert_user(callback.from_user)
    room = await create_room(user.id, callback.message.chat.id, game_code, visibility)
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Oyuncu olarak katıl", callback_data=f"room:join:{room.code}")],
        [InlineKeyboardButton(text="▶️ Oyunu başlat", callback_data=f"room:start:{room.id}")],
    ])
    await callback.message.answer(
        f"🐧 *Puffin {game_code.upper()} odası*\nOda kodu: `{room.code}`\n"
        "Arkadaşların katıldıktan sonra oda sahibi oyunu başlatabilir.",
        reply_markup=keyboard,
    )
    await callback.answer("Oda oluşturuldu.")


@router.callback_query(F.data == "party:menu")
async def party_menu_callback(callback: CallbackQuery) -> None:
    if callback.message is None:
        return
    choices = [[InlineKeyboardButton(text="🃏 UNO", callback_data="party:create:uno")]]
    if callback.message.chat.type in {"group", "supergroup"}:
        choices.extend([
            [InlineKeyboardButton(text="🤐 Tabu", callback_data="party:create:taboo")],
            [InlineKeyboardButton(text="🕵️ Codenames", callback_data="party:create:codenames")],
            [InlineKeyboardButton(text="🧠 Quiz", callback_data="party:create:quiz")],
            [InlineKeyboardButton(text="🔤 Kelime Zinciri", callback_data="party:create:wordchain")],
        ])
    keyboard = InlineKeyboardMarkup(inline_keyboard=choices)
    await callback.message.edit_text("🐧 *Puffin Parti Oyunları*\nOynamak istediğin oyunu seç:", reply_markup=keyboard)
    await callback.answer()


@router.message(Command("kickroom"))
async def kick_room_command(message: Message) -> None:
    if not message.from_user or not message.reply_to_message or not message.reply_to_message.from_user:
        await message.answer("Bir oyuncunun mesajına yanıt vererek kullan: /kickroom ODA_KODU")
        return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) != 2:
        await message.answer("Kullanım: bir oyuncuya yanıtla ve /kickroom ODA_KODU yaz.")
        return
    room = await get_room(parts[1].strip())
    if room is None:
        await message.answer("Oda bulunamadı.")
        return
    owner = await upsert_user(message.from_user)
    target = await upsert_user(message.reply_to_message.from_user)
    _, status = await kick_room_player(room.id, owner.id, target.id)
    labels = {
        "not_found": "Oda bulunamadı.", "not_owner": "Yalnızca oda sahibi oyuncu çıkarabilir.",
        "already_started": "Oyun başladıktan sonra oyuncu çıkarılamaz.",
        "cannot_kick_owner": "Oda sahibi kendisini çıkaramaz.",
        "not_member": "Bu oyuncu odada değil.", "kicked": "Oyuncu odadan çıkarıldı.",
    }
    await message.answer(labels.get(status, status))
