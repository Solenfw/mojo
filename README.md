# Mojo

Mojo is an AI-assisted Japanese language learning platform for learners working toward the JLPT. It has a FastAPI backend and a Next.js frontend, and uses Google Gemini for conversation practice (Kaiwa), pronunciation and handwriting feedback.

## Layout

```text
mojo/
├── client/                 # Next.js frontend (React 19, Tailwind CSS v4, npm)
│   └── openapi.json        # API contract exported from the server; source of src/types/api.generated.ts
├── server/                 # FastAPI backend (Python 3.12, uv), see server/README.md
├── .github/workflows/      # CI: lint, types, migrations, tests, client build, contract drift
├── .pre-commit-config.yaml # ruff on staged server files (`make hooks`)
├── docker-compose.yml      # Local PostgreSQL (and the API image)
└── Makefile                # The single entry point for every command
```

## Prerequisites

* [Node.js](https://nodejs.org/) 22 LTS and npm
* [uv](https://github.com/astral-sh/uv) for the Python backend
* Docker Engine (for PostgreSQL)

## Getting started

1. **Secrets.** Backend secrets live outside the repo, at `~/.config/secrets/mojo/.env` (override with `make ENV_FILE=...`). The Makefile is the only thing that loads them; it passes them to each command.
   ```bash
   mkdir -p ~/.config/secrets/mojo
   cp server/.env.example ~/.config/secrets/mojo/.env   # then fill in the values
   ```
   `SECRET_KEY` must be at least 32 characters (`openssl rand -hex 32`). `GEMINI_API_KEY` is optional; without it, AI features return canned responses.

2. **Install.**
   ```bash
   cd server && uv sync && cd ..
   make client-install
   make hooks            # optional: ruff on every commit
   ```

3. **Run.**
   ```bash
   make db-up            # PostgreSQL, waits until healthy
   make migrate          # apply migrations
   make dev              # API on http://localhost:8000 (docs at /docs)
   make client-dev       # web app on http://localhost:3000
   ```

## Everyday commands

Run `make` to list them all.

| Command | What it does |
| :--- | :--- |
| `make dev` / `make api` | Start the API (with or without starting the database first) |
| `make client-dev` | Start the Next.js dev server |
| `make migration m="..."` | Autogenerate a migration from model changes |
| `make migrate` / `make downgrade` | Apply all migrations / roll back the latest |
| `make test-db` then `make test` | Run the backend tests against a disposable database |
| `make lint` / `make format` | Check / fix server lint and formatting |
| `make typecheck` | mypy on the server, tsc on the client |
| `make check` | Lint, type checks and tests: what CI runs |
| `make api-types` | Regenerate the client's API types after changing server schemas |

CI (`.github/workflows/ci.yml`) runs the same checks, builds the client, and fails if `client/openapi.json` or the generated client types are out of date, so commit them after `make api-types`.

## Deploying

The client runs on **Vercel**, the API on **Render**, the database on **Supabase** (plain Postgres) and listening
media in **Cloudflare R2**. The deployed site forwards `/api/*` to Render (`client/next.config.ts`), so the
browser only ever talks to one address and the refresh cookie stays first-party.

1. **Media (R2).** Set up the bucket and upload: "Media" in `server/docs/DATA_FORMAT.md`, then `make media-upload`.
2. **Database (Supabase).** Create a project. Under Connect, copy the **Session pooler** connection string
   (port 5432; the direct connection is IPv6-only, which Render can't reach, and the transaction pooler on 6543
   breaks asyncpg). Put it in a second secrets file, `~/.config/secrets/mojo/prod.env`, as `DATABASE_URL`,
   with a `SECRET_KEY` (32+ characters), then load the schema, content and demo users from your machine:
   ```bash
   make migrate content-import seed ENV_FILE=~/.config/secrets/mojo/prod.env
   ```
3. **API (Render).** Dashboard › New › Blueprint, pick this repo: `render.yaml` creates `mojo-api` from
   `server/Dockerfile` and runs migrations on every deploy. Fill in `DATABASE_URL` (the same string),
   `GEMINI_API_KEY`, `GEMINI_BASE_URL` and `GEMINI_PROXY_SECRET` (below), `GOOGLE_CLIENT_ID` (Google sign-in), `MEDIA_BASE_URL` (the bucket's `https://pub-….r2.dev`),
   the four `R2_*` values (for profile picture uploads) and `FRONTEND_ORIGINS` (`["https://<your-app>.vercel.app"]`;
   only CORS uses it, and the browser reaches the API through Vercel, so `[]` works until you know the address).
   Check `https://mojo-api.onrender.com/healthz`.
4. **Client (Vercel).** New Project › this repo, Root Directory `client`. Set `API_PROXY_TARGET` to the Render
   address (`https://mojo-api.onrender.com`), `NEXT_PUBLIC_GOOGLE_CLIENT_ID` to the same Client ID as Render's
   `GOOGLE_CLIENT_ID`, and leave `NEXT_PUBLIC_API_URL` unset. In the Google Cloud console (Google Auth Platform ›
   Clients), add the Vercel address to the client's **Authorized JavaScript origins**, or the button won't sign in.
5. **Gemini from Render.** Google refuses Gemini calls from some hosting regions ("User location is not supported"),
   Render's Singapore among them. The client's `/gemini` route (`client/src/app/gemini`) forwards them from Vercel's US
   region instead. Generate a secret (`openssl rand -hex 32`) and set it as `GEMINI_PROXY_SECRET` on both Vercel and
   Render; on Render also set `GEMINI_BASE_URL` to `https://<your-app>.vercel.app/gemini`. Without the secret the route
   answers 404.

Render's free plan sleeps after 15 minutes without traffic and takes about a minute to wake, so open
`/healthz` shortly before a demo. Supabase's free plan pauses a project after a week without activity.
