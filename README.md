# Private ID Based Secure Messaging Application

A private messaging platform where users register with mobile OTP, get a
unique **User ID**, and can only be found and contacted via that User ID —
mobile numbers are never exposed to other users.

Backend: FastAPI + SQLAlchemy + WebSocket. Frontend: Bootstrap 5 mobile-first
server-rendered pages (no React/heavy framework), PWA-ready.

---

## 1. Project Structure

```
private-chat-app/
  backend/
    app/
      main.py            FastAPI app, page routes, router wiring
      config.py           Settings from environment variables
      database.py
      models/              SQLAlchemy models (user, otp, chat, admin)
      schemas/              Pydantic request/response models
      routes/                auth, users, chat_requests, messages, admin, websocket
      services/               security (JWT/bcrypt), otp_service, sms_service
      websocket/               connection manager
    migrations/              Alembic migrations
    main.py                  `python main.py` launcher
    create_admin.py          CLI to create the first admin account
    requirements.txt         Core deps (SQLite-friendly, Termux-safe)
    requirements-prod.txt    Adds psycopg2/gunicorn/redis for production
  frontend/
    templates/               11 mobile pages (splash, login, otp, ... admin)
    static/{css,js,images}
  docker/nginx/nginx.conf
  Dockerfile
  docker-compose.yml
  .env.example
```

---

## 2. Quick Start — Termux (Android)

```bash
pkg update && pkg install python git -y
git clone <your-repo-url> private-chat-app
cd private-chat-app/backend

python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

cp ../.env.example ../.env
# Edit ../.env if you want, defaults work out of the box (SQLite + console OTP)

python main.py
```

Open **http://127.0.0.1:8000** in a browser. OTPs are printed to the terminal
(`SMS_PROVIDER=console`) so you can test registration without any SMS
provider account or cost.

The same steps work identically on any local machine (Linux/macOS/WSL) —
just skip the `pkg install` line.

---

## 3. Quick Start — Production (Docker, recommended)

```bash
cp .env.example .env
# Edit .env: set a strong SECRET_KEY, a real SMS_PROVIDER + keys,
# and APP_ENV=production (DATABASE_URL is overridden by docker-compose to Postgres)

docker compose up -d --build

# Run migrations inside the running app container
docker compose exec app alembic upgrade head

# Create your first admin account
docker compose exec app python create_admin.py admin YourStrongPassword123
```

The stack brings up: FastAPI app (Gunicorn+Uvicorn workers), PostgreSQL, Redis,
and Nginx as a reverse proxy on port 80 (with WebSocket upgrade already
configured in `docker/nginx/nginx.conf`).

---

## 4. Manual Production Deployment (Ubuntu VPS, no Docker)

```bash
sudo apt update && sudo apt install python3.12 python3.12-venv postgresql nginx -y

git clone <your-repo-url> /opt/private-chat-app
cd /opt/private-chat-app/backend
python3.12 -m venv venv
source venv/bin/activate
pip install -r requirements-prod.txt

cp ../.env.example ../.env   # edit: DATABASE_URL -> your Postgres, SECRET_KEY, SMS provider

alembic upgrade head
python create_admin.py admin YourStrongPassword123

# Run with Gunicorn (systemd service recommended for real deployments)
gunicorn -k uvicorn.workers.UvicornWorker app.main:app --bind 127.0.0.1:8000 --workers 4
```

Point Nginx at `127.0.0.1:8000` using the config in `docker/nginx/nginx.conf`
as a starting point (it already includes the `/ws/` WebSocket upgrade block),
then obtain a TLS certificate (e.g. via Certbot) for HTTPS/WSS.

---

## 5. Database Migrations (Alembic)

An initial migration (`migrations/versions/0001_initial.py`) creates all
tables. In development, `main.py` also auto-creates tables from the models
for convenience (skipped when `APP_ENV=production`, where Alembic is
authoritative).

```bash
# Apply migrations
alembic upgrade head

# After changing a model, generate a new migration
alembic revision --autogenerate -m "describe your change"
```

---

## 6. SMS OTP Providers

Default is `SMS_PROVIDER=console`, which logs the OTP to the server console —
ideal for development/Termux with zero cost. To go live, set `SMS_PROVIDER`
in `.env` to one of `msg91`, `twilio`, `aws_sns`, or `fast2sms` and fill in
the matching credentials block in `.env.example`. `twilio` and `aws_sns` need
`pip install twilio boto3` respectively (not in requirements.txt by default
to keep the Termux install light — add them if you use those providers).

---

## 7. Security Notes

- Passwords and OTPs are hashed with bcrypt; **plaintext is never stored**.
- Mobile numbers are private: no API response other than `/api/users/me`
  (your own profile) ever includes it, and even there it's masked.
- `/api/users/search` matches only against the public `user_id` field.
- JWT auth (`ACCESS_TOKEN_EXPIRE_MINUTES` in `.env`) protects all
  user-scoped endpoints; a separate admin-scoped JWT protects `/api/admin/*`.
- Rate limiting (slowapi) is applied to OTP sending; extend `limiter.limit()`
  to other endpoints as needed for your threat model.
- Set a strong, random `SECRET_KEY` before deploying — never use the
  `.env.example` default in production.

This is a solid foundation, not a finished security audit — before handling
real user data at scale, get an independent security review, add
CSRF protection for any cookie-based flows you add, and consider migrating
the in-memory WebSocket connection manager to a Redis-backed pub/sub for
multi-instance scaling.

---

## 8. Roadmap / Extension Points

The architecture (UUID primary keys, separate `services/` layer, pluggable
SMS gateway, WebSocket manager) is intentionally structured to make these
straightforward to add later: group chat, voice/video calls, file sharing,
end-to-end encryption, push notifications, multi-device login, premium tiers.
