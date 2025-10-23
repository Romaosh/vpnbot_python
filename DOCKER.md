Docker Deployment

Prerequisites
- Docker and Docker Compose installed on the server.
- A valid Telegram bot token in `.env` as `SERVICE_BOT_TOKEN`.

Build and Run

1) Copy the repo to the server and cd into it.

2) Ensure `.env` contains at least:

```
SERVICE_BOT_TOKEN=123:ABC
# optional
SERVICE_BOT_CHAT_IDS=11111111,22222222
SERVICE_BOT_LANG=ru
# explicitly set DB (optional; default already points to /app/bot.db)
# SERVICE_DATABASE_URL=sqlite:////app/bot.db
```

3) Build image and start container:

```
docker compose build
docker compose up -d
```

Notes
- The compose file mounts `./bot.db` into the container at `/app/bot.db` so data persists.
- The bot does not expose ports; it only makes outbound requests to Telegram.
- Logs: `docker compose logs -f`
- Stop: `docker compose down`

