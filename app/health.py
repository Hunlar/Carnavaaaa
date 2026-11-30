"""Standalone Heroku web dyno health endpoint."""
from aiohttp import web
from app.config import get_settings


async def health(_: web.Request) -> web.Response:
    return web.json_response({"status": "ok", "service": "puffin-game-box"})


def create_health_app() -> web.Application:
    app = web.Application()
    app.router.add_get("/", health)
    app.router.add_get("/health", health)
    return app


if __name__ == "__main__":
    settings = get_settings()
    web.run_app(create_health_app(), host=settings.healthcheck_host, port=settings.healthcheck_port)
