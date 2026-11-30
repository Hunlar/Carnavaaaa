from pathlib import Path

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, FSInputFile, InlineKeyboardButton, InlineKeyboardMarkup, Message

from app.services.banner_images import telegram_safe_banner
from app.keyboards.menus import home_menu_keyboard
from app.services.custom_emojis import tg_emoji


router = Router(name="puffin_brand")
HELP_BANNER = Path(__file__).resolve().parents[2] / "assets" / "help-banner.jpg"

ABOUT_TEXT = (
    f"{tg_emoji('brand', '👑')} <b>Puffin Game Box</b>\n"
    "Telegram için mini oyun platformu.\n\n"
    f"{tg_emoji('games', '🎮')} Oyunları özel sohbetlerde ve gruplarda oynayabilirsin.\n"
    "⭐ Oyun oynayarak XP kazan, seviyeni yükselt ve başarımlar aç.\n\n"
    f"{tg_emoji('channel', '📱')} Destek: @sancakmain\n"
    "👨‍💻 Geliştirici: @Byatillaozturk"
)

ABOUT_KEYBOARD = InlineKeyboardMarkup(inline_keyboard=[
    [InlineKeyboardButton(text="🆘 Destek kanalı", url="https://t.me/sancakmain")],
    [InlineKeyboardButton(text="👨‍💻 Geliştirici", url="https://t.me/Byatillaozturk")],
])


@router.message(Command("about"))
async def about_command(message: Message) -> None:
    if (safe_banner := telegram_safe_banner(str(HELP_BANNER))) is not None:
        try:
            await message.answer_photo(FSInputFile(safe_banner), caption=ABOUT_TEXT, reply_markup=ABOUT_KEYBOARD, parse_mode="HTML")
            return
        except TelegramBadRequest as exc:
            if "IMAGE_PROCESS_FAILED" not in str(exc):
                raise
    await message.answer(ABOUT_TEXT, reply_markup=ABOUT_KEYBOARD, parse_mode="HTML")


@router.message(Command("help"))
async def help_command(message: Message) -> None:
    help_text = (
        f"{tg_emoji('help', 'ℹ️')} <b>Puffin Game Box Yardım</b>\n"
        "/start — Ana menü\n"
        "/games — Oyunları listele\n"
        "/profile — Profilin ve XP durumun\n"
        "/about — Destek ve geliştirici bilgileri"
    )
    if (safe_banner := telegram_safe_banner(str(HELP_BANNER))) is not None:
        try:
            await message.answer_photo(FSInputFile(safe_banner), caption=help_text, reply_markup=ABOUT_KEYBOARD, parse_mode="HTML")
            return
        except TelegramBadRequest as exc:
            if "IMAGE_PROCESS_FAILED" not in str(exc):
                raise
    await message.answer(help_text, reply_markup=ABOUT_KEYBOARD, parse_mode="HTML")


@router.callback_query(F.data == "menu:help")
async def help_menu_callback(callback: CallbackQuery) -> None:
    if callback.message is None:
        await callback.answer()
        return
    text = (
        f"{tg_emoji('brand', '👑')} <b>Puffin Game Box — Hızlı Başlangıç</b>\n\n"
        f"1. {tg_emoji('games', '🎮')} <b>Oyunları keşfet</b> düğmesine dokun.\n"
        "2. Listeden istediğin oyunu seç.\n"
        "3. Oyunun ekranındaki <b>Nasıl oynanır?</b> düğmesini kullan.\n\n"
        "<b>Kısayollar</b>\n"
        "/start — Ana ekran\n"
        "/games — Oyun listesi\n"
        "/profile — Profil ve istatistikler\n"
        "/help — Bu yardım ekranı\n\n"
        f"{tg_emoji('group', '📱')} Bir grupta oynamak için botu gruba ekle ve oyunun grup seçeneğini kullan."
    )
    await callback.message.edit_caption(caption=text, reply_markup=home_menu_keyboard(), parse_mode="HTML") if callback.message.photo else await callback.message.edit_text(text, reply_markup=home_menu_keyboard(), parse_mode="HTML")
    await callback.answer()
