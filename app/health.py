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


async def main() -> None:
    settings = get_settings()
    runner = web.AppRunner(create_health_app())
    await runner.setup()
    site = web.TCPSite(runner, settings.healthcheck_host, settings.healthcheck_port)
    await site.start()
    await web._run_app(create_health_app(), host=settings.healthcheck_host, port=settings.healthcheck_port)


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
