from sqlalchemy import select

from app.db.models import GroupLanguage
from app.db.session import SessionLocal


async def get_group_language(chat_id: int) -> str | None:
    async with SessionLocal() as session:
        result = await session.execute(select(GroupLanguage.language_code).where(GroupLanguage.chat_id == chat_id))
        return result.scalar_one_or_none()


async def set_group_language(chat_id: int, language_code: str, admin_user_id: int) -> None:
    async with SessionLocal() as session:
        result = await session.execute(select(GroupLanguage).where(GroupLanguage.chat_id == chat_id))
        setting = result.scalar_one_or_none()
        if setting is None:
            session.add(GroupLanguage(chat_id=chat_id, language_code=language_code, updated_by_user_id=admin_user_id))
        else:
            setting.language_code = language_code
            setting.updated_by_user_id = admin_user_id
        await session.commit()
