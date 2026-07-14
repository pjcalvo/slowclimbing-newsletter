# Slow Climbing

A weekly climbing newsletter that automatically aggregates content (videos, articles,
news, podcasts) from popular sources, compiles a draft issue for review, and sends it to
subscribers via [Buttondown](https://buttondown.com).

## How it works

1. **Ingest** — pull RSS/Atom feeds (YouTube, climbing news sites, Reddit, podcasts) into a
   local database, de-duplicated by URL.
2. **Curate** — select the last 7 days of items, group them into sections, and cap each
   section so issues stay tight.
3. **Draft** — render a Markdown issue and push it to Buttondown as a *draft*.
4. **Review & send** — edit/approve in Buttondown, then send (or trigger the send endpoint).

Subscriber management and delivery are handled entirely by Buttondown.

## Requirements

- Python 3.10+
- [Poetry](https://python-poetry.org/) 2.x
- Docker + Docker Compose for local Postgres
- A Buttondown account on a paid plan (only needed to push/send drafts)

## Setup

```bash
poetry install
cp .env.example .env   # then fill in BUTTONDOWN_API_KEY when ready to send
docker compose up -d db
```

Edit `sources.yaml` to add or remove feeds.

The default `.env.example` database URL points at the local Docker Compose Postgres service:
`postgresql+psycopg://slowclimbing:slowclimbing@localhost:5432/slowclimbing`.

## Run
Run the app on the host against local Docker Compose Postgres:

```bash
poetry run uvicorn app.main:app --reload
```

Or run both the app and Postgres in Docker Compose:

```bash
docker compose --profile app up --build
```

Then, in another terminal:

```bash
# Pull the latest items from all feeds
curl -X POST http://127.0.0.1:8000/ingest

# See what was collected
curl http://127.0.0.1:8000/items

# Compile this week's issue and push a Buttondown draft (needs API key)
curl -X POST http://127.0.0.1:8000/issues/compile

# Approve & send a compiled issue
curl -X POST http://127.0.0.1:8000/issues/1/send
```

To compile locally without touching Buttondown, use `POST /issues/compile?push=false`.

## Website

The app also serves a minimal public website:

- `GET /` — landing page with a signup form and the latest collected links.
- `POST /subscribe` — HTML form endpoint that adds the email to Buttondown.

The signup form requires `BUTTONDOWN_API_KEY` in `.env`. Without it, the page still renders
and shows the latest links, but submissions will display a configuration error.

## Endpoints

- `GET /health` — liveness check.
- `GET /` — public landing page.
- `POST /subscribe` — public signup form (passthrough to Buttondown).
- `POST /ingest` — fetch all feeds now.
- `GET /items` — list recent candidate items.
- `POST /issues/compile` — build + render this week's issue; pushes a Buttondown draft
  (`?push=false` to skip).
- `POST /issues/{id}/send` — approve & send a compiled issue.
- `POST /subscribers` — add a subscriber (passthrough to Buttondown).

## Tests & linting

```bash
poetry run pytest
poetry run ruff check .
```

## Deploy to Fly.io

The repo includes a Fly-ready `Dockerfile`.

```bash
# Create the Fly app and fly.toml from the Dockerfile (pick an app name/region when prompted)
fly launch --dockerfile Dockerfile --no-deploy

# Store Buttondown API key as a Fly secret (required for signup + draft pushing)
fly secrets set BUTTONDOWN_API_KEY=your_buttondown_api_key
# Store the Supabase Postgres connection string as a Fly secret
fly secrets set DATABASE_URL='postgresql://postgres.<project-ref>:<password>@aws-0-<region>.pooler.supabase.com:6543/postgres?sslmode=require'

# Optional: override the small header image shown at the top of email issues
fly secrets set NEWSLETTER_HEADER_IMAGE_URL='https://slowclimbing.fly.dev/static/merch-coming-soon.jpg'
  destination = "/data"
```

Supabase often provides a `postgresql://...` connection string. The app normalizes plain
`postgresql://` and `postgres://` URLs to SQLAlchemy's `postgresql+psycopg://` driver internally,
so either form is accepted.

Make sure Fly routes traffic to port `8080` in `fly.toml`:

```toml
[http_service]
  internal_port = 8080
  force_https = true
```

Deploy:

```bash
fly deploy
```

Notes:

- Keep this app at one machine while using the in-process scheduler.
- If `ENABLE_SCHEDULER=true`, use an always-on machine (`min_machines_running = 1`) so the weekly
  job can actually run.
- If you prefer Fly auto-stop/scale-to-zero, set `ENABLE_SCHEDULER=false` and trigger `/ingest`
  plus `/issues/compile` from an external cron/manual process.

## Configuration

All settings live in `.env` (see `.env.example`). Feeds live in `sources.yaml`.
