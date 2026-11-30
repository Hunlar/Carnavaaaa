from aiogram import Router
from aiogram.filters import Command
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message

router = Router(name="puffin_brand")

ABOUT_TEXT = (
    "🐧 *Puffin Game Box*\n"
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
    await message.answer(ABOUT_TEXT, reply_markup=ABOUT_KEYBOARD)


@router.message(Command("help"))
async def help_command(message: Message) -> None:
    await message.answer(
        "🐧 *Puffin Game Box Yardım*\n"
        "/start — Ana menü\n"
        "/games — Oyunları listele\n"
        "/profile — Profilin ve XP durumun\n"
        "/party — UNO, Tabu, Codenames ve Quiz menüsü\n"
        "/room oyun_kodu [private|group] — Oda oluştur\n"
        "/joinroom ODA_KODU — Odaya katıl\n"
        "/leaveroom ODA_KODU — Odadan ayrıl\n"
        "/kickroom ODA_KODU — Yanıtlanan oyuncuyu odadan çıkar\n"
        "/missions — Günlük ve haftalık görevler\n"
        "/achievements — Başarımların\n"
        "/myid — Telegram kullanıcı ID'ni göster\n"
        "/about — Destek ve geliştirici bilgileri",
        reply_markup=ABOUT_KEYBOARD,
    )


@router.message(Command("myid"))
async def my_id_command(message: Message) -> None:
    if message.from_user:
        await message.answer(f"Telegram kullanıcı ID'n: `{message.from_user.id}`")
