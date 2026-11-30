import unittest

from app.config import Settings


class DatabaseConfigTests(unittest.TestCase):
    def test_heroku_postgres_url_is_normalized(self):
        settings = Settings(BOT_TOKEN="123456:TEST", DATABASE_URL="postgres://user:pass@host/db")
        self.assertEqual(settings.sqlalchemy_database_url, "postgresql+asyncpg://user:pass@host/db")

    def test_existing_asyncpg_url_is_preserved(self):
        url = "postgresql+asyncpg://user:pass@localhost/db"
        settings = Settings(BOT_TOKEN="123456:TEST", DATABASE_URL=url)
        self.assertEqual(settings.sqlalchemy_database_url, url)


if __name__ == "__main__":
    unittest.main()
