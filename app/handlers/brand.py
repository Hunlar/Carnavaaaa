from pathlib import Path

from aiogram import Router
from aiogram.filters import Command
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import FSInputFile, InlineKeyboardButton, InlineKeyboardMarkup, Message

router = Router(name="puffin_brand")
HELP_BANNER = Path(__file__).resolve().parents[2] / "assets" / "help-banner.jpg"

ABOUT_TEXT = (
    "🐧 <b>Puffin Game Box</b>\n"
    "Telegram için mini oyun platformu.\n\n"
    "🎮 Oyunları özel sohbetlerde ve gruplarda oynayabilirsin.\n"
    "⭐ Oyun oynayarak XP kazan, seviyeni yükselt ve başarımlar aç.\n\n"
    "🆘 Destek: @sancakmain\n"
    "👨‍💻 Geliştirici: @Byatillaozturk"
)

ABOUT_KEYBOARD = InlineKeyboardMarkup(inline_keyboard=[
    [InlineKeyboardButton(text="🆘 Destek kanalı", url="https://t.me/sancakmain")],
    [InlineKeyboardButton(text="👨‍💻 Geliştirici", url="https://t.me/Byatillaozturk")],
])


@router.message(Command("about"))
async def about_command(message: Message) -> None:
    if HELP_BANNER.is_file():
        try:
            await message.answer_photo(FSInputFile(HELP_BANNER), caption=ABOUT_TEXT, reply_markup=ABOUT_KEYBOARD, parse_mode="HTML")
            return
        except TelegramBadRequest as exc:
            if "IMAGE_PROCESS_FAILED" not in str(exc):
                raise
    await message.answer(ABOUT_TEXT, reply_markup=ABOUT_KEYBOARD, parse_mode="HTML")


@router.message(Command("help"))
async def help_command(message: Message) -> None:
    help_text = (
        "🐧 <b>Puffin Game Box Yardım</b>\n"
        "/start — Ana menü\n"
        "/games — Oyunları listele\n"
        "/profile — Profilin ve XP durumun\n"
        "/about — Destek ve geliştirici bilgileri"
    )
    if HELP_BANNER.is_file():
        try:
            await message.answer_photo(FSInputFile(HELP_BANNER), caption=help_text, reply_markup=ABOUT_KEYBOARD, parse_mode="HTML")
            return
        except TelegramBadRequest as exc:
            if "IMAGE_PROCESS_FAILED" not in str(exc):
                raise
    await message.answer(help_text, reply_markup=ABOUT_KEYBOARD, parse_mode="HTML")
