from aiogram import Router
from aiogram.filters import Command
from pathlib import Path
from aiogram.types import FSInputFile, InlineKeyboardButton, InlineKeyboardMarkup, Message

from app.services.custom_emojis import send_pack_emoji_message, send_pack_emoji_photo

router = Router(name="puffin_brand")
HELP_BANNER = Path(__file__).resolve().parents[2] / "assets" / "help-banner.jpg"

ABOUT_TEXT = (
    "🐧 Puffin Game Box\n"
    "Telegram için mini oyun platformu.\n\n"
    "🎮 Oyunları özel sohbetlerde ve gruplarda oynayabilirsin.\n"
    "⭐ Oyun oynayarak XP kazan, seviyeni yükselt ve başarımlar aç.\n\n"
    "🆘 Destek ve iletişim bağlantıları yakında duyurulacak."
)

ABOUT_KEYBOARD = None


@router.message(Command("about"))
async def about_command(message: Message) -> None:
    await send_pack_emoji_message(message, ABOUT_TEXT, reply_markup=ABOUT_KEYBOARD)


@router.message(Command("help"))
async def help_command(message: Message) -> None:
    help_text = (
        "🐧 Puffin Game Box Yardım\n"
        "/start — Ana menü\n"
        "/games — Oyunları listele\n"
        "/profile — Profilin ve XP durumun\n"
        "/party — UNO, Tabu, Codenames, Quiz ve Kelime Zinciri menüsü\n"
        "/room oyun_kodu [private|group] — Oda oluştur\n"
        "/joinroom ODA_KODU — Odaya katıl\n"
        "/leaveroom ODA_KODU — Odadan ayrıl\n"
        "/kickroom ODA_KODU — Yanıtlanan oyuncuyu odadan çıkar\n"
        "/clue ODA_KODU KELİME SAYI — Codenames ipucu\n"
        "/stopguess ODA_KODU — Codenames turunu bitir\n"
        "/quiznext ODA_KODU — Sonraki quiz sorusu\n"
        "/wordchain — Kelime zinciri kuralları\n"
        "/word ODA_KODU KELİME — Kelime gönder\n"
        "/wordstop ODA_KODU — Oyunu bitir (oda sahibi)\n"
        "/missions — Günlük ve haftalık görevler\n"
        "/achievements — Başarımların\n"
        "/myid — Telegram kullanıcı ID'ni göster\n"
        "/about — Puffin Game Box hakkında"
    )
    if HELP_BANNER.is_file():
        await send_pack_emoji_photo(message, FSInputFile(HELP_BANNER), help_text)
    else:
        await send_pack_emoji_message(message, help_text, reply_markup=ABOUT_KEYBOARD)


@router.message(Command("myid"))
async def my_id_command(message: Message) -> None:
    if message.from_user:
        await message.answer(f"Telegram kullanıcı ID'n: `{message.from_user.id}`")
