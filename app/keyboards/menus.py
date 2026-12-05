from itertools import groupby

from aiogram.enums import ButtonStyle, ChatType
from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.services.custom_emojis import UI, GAME_EMOJI_IDS


def main_menu_keyboard(lang: dict[str, str], chat_type=None, page: int = 1) -> InlineKeyboardMarkup:
    # Deferred import to avoid circular dependency (common.py imports menus.py at top level)
    from app.handlers.common import GAMES

    builder = InlineKeyboardBuilder()
    layout: list[int] = []

    def _add_game_rows(games_subset, row_key_fn) -> None:
        """Add game buttons grouped by row, preserving GAMES list order within each row."""
        sorted_games = sorted(games_subset, key=row_key_fn)
        for _row, row_iter in groupby(sorted_games, key=row_key_fn):
            row_games = list(row_iter)
            for g in row_games:
                cb = f"game:{g.open_suffix}"
                # Older/incomplete translation packs may not contain every game key.
                # Keep the menu usable and fall back to a readable game label.
                fallback_icons = {
                    "xo": "❌⭕", "four": "🔴", "sea": "🚢", "sw": "🐑",
                    "mines": "💣", "lightsout": "💡", "npuzzle": "🧩",
                    "mastermind": "🎯", "bullscows": "🐂", "wordle": "📝",
                    "hang": "😵", "mem": "🧠", "bj": "🃏", "rand": "🎲",
                    "rps": "✊", "rpssl": "🖖",
                }
                icon = lang.get(f"icon-{g.open_suffix}") or fallback_icons.get(g.open_suffix, "🎮")
                name = lang.get(f"game-{g.open_suffix}") or g.code.replace("_", " ").title()
                text = name if len(name) <= 24 else name[:21] + "…"
                game_emoji_index = next(i for i, item in enumerate(GAMES) if item.open_suffix == g.open_suffix)
                builder.button(text=text, callback_data=cb, icon_custom_emoji_id=str(GAME_EMOJI_IDS[game_emoji_index % len(GAME_EMOJI_IDS)]))
            layout.append(len(row_games))

    if chat_type in ("group", "supergroup"):
        group_games = [g for g in GAMES if g.group_row is not None]
        _add_game_rows(group_games, lambda g: g.group_row)
        builder.button(text="🎯 Kelime Avı", callback_data="wordhunt:menu")
        layout.append(1)
        builder.button(text=lang["menu-top"], callback_data="menu:top", style=ButtonStyle.PRIMARY, icon_custom_emoji_id=str(UI["leaderboard"]))
        builder.button(text=lang["menu-donate"], callback_data="menu:donate", style=ButtonStyle.SUCCESS, icon_custom_emoji_id=str(UI["donate"]))
        layout.append(2)
    else:
        ds = lang["menu-page-duel-solo"]
        s = lang["menu-page-solo"]
        if page == 1:
            builder.button(text=f"{ds}  |  {s} ➡", callback_data="menu:page:2", style=ButtonStyle.PRIMARY)
        else:
            builder.button(text=f"← {ds}  |  {s}", callback_data="menu:page:1", style=ButtonStyle.PRIMARY)
        layout.append(1)

        page_games = [g for g in GAMES if g.menu_page == page]
        _add_game_rows(page_games, lambda g: g.menu_row)

        builder.button(text=lang["menu-top"], callback_data="menu:top", style=ButtonStyle.PRIMARY, icon_custom_emoji_id=str(UI["leaderboard"]))
        builder.button(text=lang["menu-donate"], callback_data="menu:donate", style=ButtonStyle.SUCCESS, icon_custom_emoji_id=str(UI["donate"]))
        layout.append(2)
        builder.button(text=lang["menu-profile"], callback_data="menu:profile", style=ButtonStyle.SUCCESS, icon_custom_emoji_id=str(UI["profile"]))
        builder.button(text=lang["menu-feedback"], callback_data="menu:feedback", style=ButtonStyle.SUCCESS, icon_custom_emoji_id=str(UI["feedback"]))
        layout.append(2)

    builder.adjust(*layout)
    return builder.as_markup()


def game_menu_keyboard(
    lang: dict[str, str],
    game_code: str,
    extra_setting_key: str | None = None,
    extra_duel_key: str | None = None,
    extra_group_key: str | None = None,
    chat_type: ChatType | str | None = None,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    layout = []

    if (chat_type in ("group", "supergroup") and extra_group_key):
        builder.button(text=lang[f"menu-{extra_group_key}"], callback_data=f"game:{extra_group_key}:{game_code}", icon_custom_emoji_id=str(UI["group"]))
        layout.append(1)
    else:
        builder.button(text=lang["menu-bot"], callback_data=f"game:bot:{game_code}", icon_custom_emoji_id=str(UI["games"]))
        layout.append(1)
        if extra_duel_key:
            builder.button(text=lang[f"menu-{extra_duel_key}"], callback_data=f"game:{extra_duel_key}:{game_code}", icon_custom_emoji_id=str(UI["profile"]))
            layout.append(1)

    if extra_setting_key:
        builder.button(text=lang[f"menu-{extra_setting_key}"], callback_data=f"game:{extra_setting_key}:{game_code}")
        layout.append(1)

    builder.button(text=lang["menu-stat"], callback_data=f"game:stat:{game_code}", style=ButtonStyle.PRIMARY, icon_custom_emoji_id=str(UI["profile"]))
    builder.button(text=lang["menu-top"], callback_data=f"game:top:{game_code}", style=ButtonStyle.PRIMARY, icon_custom_emoji_id=str(UI["leaderboard"]))
    layout.append(2)
    builder.button(text=lang["menu-help"], callback_data=f"game:help:{game_code}", style=ButtonStyle.SUCCESS, icon_custom_emoji_id=str(UI["help"]))
    builder.button(text=lang["main-back"], callback_data="main:back", style=ButtonStyle.SUCCESS, icon_custom_emoji_id=str(UI["back"]))
    layout.append(2)

    builder.adjust(*layout)
    return builder.as_markup()


def profile_keyboard(lang: dict[str, str]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=lang["menu-streaks"], callback_data="profile:streaks", style=ButtonStyle.PRIMARY, icon_custom_emoji_id=str(UI["fire"]))
    builder.button(text=lang["menu-stat"], callback_data="profile:stats", style=ButtonStyle.PRIMARY, icon_custom_emoji_id=str(UI["stats"]))
    builder.button(text=lang["menu-rankings"], callback_data="profile:rankings", style=ButtonStyle.PRIMARY, icon_custom_emoji_id=str(UI["leaderboard"]))

    builder.button(text=lang["menu-xp"], callback_data="profile:xp", icon_custom_emoji_id=str(UI["xp"]))
    builder.button(text=lang["menu-name"], callback_data="profile:name", icon_custom_emoji_id=str(UI["name"]))

    builder.button(text=lang["menu-lang"], callback_data="profile:lang", icon_custom_emoji_id=str(UI["language"]))
    builder.button(text=lang["menu-tz"], callback_data="profile:tz", icon_custom_emoji_id=str(UI["timezone"]))

    builder.button(text=lang["main-back"], callback_data="main:back", style=ButtonStyle.SUCCESS, icon_custom_emoji_id=str(UI["back"]))
    builder.adjust(3, 2, 2, 1)
    return builder.as_markup()


def display_name_keyboard(
    lang: dict[str, str],
    first_name: str | None,
    last_name: str | None,
    username: str | None,
    purchased_anon: bool = False,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    fn, ln, un = first_name or "", last_name or "", username or ""
    if fn:
        builder.button(text=fn, callback_data="profile:name:set:first")
    if ln:
        builder.button(text=ln, callback_data="profile:name:set:last")
    if fn and ln:
        builder.button(text=f"{fn} {ln}", callback_data="profile:name:set:first_last")
        builder.button(text=f"{ln} {fn}", callback_data="profile:name:set:last_first")
    if un:
        builder.button(text=f"@{un}", callback_data="profile:name:set:username")
    if purchased_anon:
        builder.button(text="#####", callback_data="profile:name:set:anon")
    else:
        builder.button(text="##### = 5 ⭐", callback_data="profile:name:buy:anon")
    builder.button(text=lang["main-back"], callback_data="menu:profile", style=ButtonStyle.SUCCESS)
    builder.adjust(1)
    return builder.as_markup()


def rankings_keyboard(lang: dict[str, str]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=lang["main-back"], callback_data="menu:profile", style=ButtonStyle.SUCCESS)
    builder.adjust(1)
    return builder.as_markup()


def home_menu_keyboard(lang: dict[str, str]) -> InlineKeyboardMarkup:
    """Simple first screen for users who are new to the bot."""
    builder = InlineKeyboardBuilder()
    builder.button(text=lang["home-games"], callback_data="menu:games", style=ButtonStyle.PRIMARY, icon_custom_emoji_id=str(UI["games"]))
    builder.button(text=lang["home-profile"], callback_data="menu:profile", style=ButtonStyle.SUCCESS, icon_custom_emoji_id=str(UI["profile"]))
    builder.button(text=lang["home-leaderboard"], callback_data="menu:top", icon_custom_emoji_id=str(UI["leaderboard"]))
    builder.button(text=lang["home-help"], callback_data="menu:help", icon_custom_emoji_id=str(UI["help"]))
    builder.button(text=lang["home-channel"], url="https://t.me/sancakmain", icon_custom_emoji_id=str(UI["channel"]))
    builder.button(text=lang["home-group"], url="https://t.me/ozturkordusu", icon_custom_emoji_id=str(UI["group"]))
    builder.adjust(1, 2, 1, 2)
    return builder.as_markup()
