# Heroku deployment

Puffin Game Box uses separate Heroku process types:

- `worker`: Telegram polling bot and room/session cleanup.
- `web`: health endpoint and the existing token-protected dashboard.
- `release`: runs Alembic migrations before new dynos start.

## Before first deploy

1. Create a Heroku app and connect this GitHub repository.
2. Add a managed Heroku Postgres database. The app manifest requests `heroku-postgresql:essential-0`.
3. Set `BOT_TOKEN` to the token from BotFather. Never commit it to Git.
4. Keep `BOT_USERNAME=PuffinGameBot`.
5. Set `DATABASE_SSL=true` for managed Postgres.
6. Set `ADMIN_IDS` to comma-separated numeric Telegram user IDs. The bot's `/myid` command displays the ID.
7. Set a long random `DASHBOARD_TOKEN` if the web dashboard is enabled.
8. Optionally set `REDIS_URL`. Room correctness is backed by PostgreSQL; Redis is an optional lock optimization.

## Process formation

Scale both process types to one dyno:

```sh
heroku ps:scale web=1 worker=1
```

The `release` process is run automatically by Heroku on each deployment. Do not run migrations manually at the same time.

## First verification

After deployment:

```sh
heroku logs --tail
heroku ps
```

Confirm the release phase completed, one web dyno and one worker dyno are up, and the bot responds to `/start`. Test room creation and game completion in a private chat and a Telegram group.

## Costs and credentials

Heroku dynos and the managed database are paid services; confirm current plan pricing in the Heroku dashboard before provisioning. Do not share the BotFather token, database URL, Redis URL, or dashboard token in screenshots or chat messages.
