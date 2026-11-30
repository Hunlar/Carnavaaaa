"""Heroku web dyno: health endpoints and protected admin dashboard."""
from aiohttp import web

from app.config import get_settings
from app.web import create_app


if __name__ == "__main__":
    settings = get_settings()
    web.run_app(create_app(), host=settings.healthcheck_host, port=settings.healthcheck_port)
