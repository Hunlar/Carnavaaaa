# Puffin Game Box — Architecture

## Product identity
- Bot: Puffin Game Box
- Username: @PuffinGameBot
- Support: https://t.me/sancakmain
- Developer: https://t.me/Byatillaozturk

## Supported contexts
Games are available in private chats and Telegram groups. A game declares its
own player range; there is no platform-wide player cap. The shared room rules
module is the source for minimum/maximum player validation.

## Existing platform
The original 16 games, handlers, statistics, XP progression, profile and
leaderboard services are retained. Existing solo, private duel and group match
modes remain in place during migration to a generalized room engine.

## Planned modular room lifecycle
1. Create a room in a private chat or group.
2. Open a lobby and publish join/invite controls.
3. Validate game-specific minimum/maximum players.
4. Start the game and persist its state in PostgreSQL.
5. Record events and results; award XP through the existing progression system.
6. Expire abandoned rooms and release transient Redis locks.

PostgreSQL is the durable source of truth. Redis is reserved for ephemeral
coordination, rate limiting and short-lived room lookups. Do not store the only
copy of a game state in Redis.

## Moderation / message cleanup
In groups, ordinary bot messages without inline keyboards are scheduled for
deletion after 10 seconds. Messages with inline keyboards are excluded to avoid
breaking active games. User messages and private-chat messages are never
deleted. The bot needs Telegram's delete-messages administrator permission.
Telegram API failures are non-fatal.

## Deployment
Heroku uses a worker process for polling and a web process for health checks
when required by the chosen dyno setup. Configure BOT_TOKEN, BOT_USERNAME,
DATABASE_URL, PORT and optional REDIS_URL as config vars. Run Alembic
migrations as a release phase or one-off command before starting the worker.
Procfile documents the intended process commands.

## Playable room games
UNO, Taboo, Codenames, Quiz and Word Chain use the persistent room engine. UNO hands and Taboo clue cards are sent by private message. Codenames sends the key only to each team's spymaster and accepts public clues through `/clue ROOM_CODE WORD COUNT`. Quiz supports one answer per player per round; the room owner can use `/quiznext ROOM_CODE` to advance when a player is inactive. Word Chain validates the previous word's final letter, blocks repeats and tracks points; the owner ends it with `/wordstop ROOM_CODE`.
