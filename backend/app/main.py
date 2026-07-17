"""
Private ID Based Secure Messaging Application - main entrypoint.

Run locally / on Termux:
    python main.py
Run in production (behind Nginx):
    gunicorn -k uvicorn.workers.UvicornWorker app.main:app --bind 0.0.0.0:8000 --workers 4
"""
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.config import settings
from app.database import Base, engine
from app import models  # noqa: F401  (ensures all models are registered with Base.metadata)
from app.routes import auth, users, chat_requests, messages, admin, ws_chat
from app.routes.auth import limiter

# Create tables automatically for dev/SQLite convenience.
# In production, use Alembic migrations instead (see migrations/ and README.md).
if settings.APP_ENV != "production":
    Base.metadata.create_all(bind=engine)

BASE_DIR = Path(__file__).resolve().parent.parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"

app = FastAPI(
    title=settings.APP_NAME,
    description="Private ID based secure messaging platform API",
    version="1.0.0",
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static assets (css/js/images) and server-rendered page templates
app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR / "static")), name="static")
templates = Jinja2Templates(directory=str(FRONTEND_DIR / "templates"))

# API routers
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(chat_requests.router)
app.include_router(messages.router)
app.include_router(messages.report_router)
app.include_router(admin.router)
app.include_router(ws_chat.router)


@app.get("/api/health")
def health_check():
    return {"status": "ok", "app": settings.APP_NAME, "env": settings.APP_ENV}


# ---------------------------------------------------------------------------
# Server-rendered mobile-first pages
# ---------------------------------------------------------------------------
PAGE_ROUTES = {
    "/": "splash.html",
    "/login": "login.html",
    "/otp": "otp.html",
    "/forgot-password": "forgot_password.html",
    "/create-profile": "create_profile.html",
    "/home": "home.html",
    "/search": "search.html",
    "/chats": "chat_list.html",
    "/chat/{other_user_id}": "chat_window.html",
    "/profile": "profile.html",
    "/settings": "settings.html",
    "/admin": "admin_dashboard.html",
}


@app.get("/", response_class=HTMLResponse)
def splash(request: Request):
    return templates.TemplateResponse("splash.html", {"request": request, "app_name": settings.APP_NAME})


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request, "app_name": settings.APP_NAME})


@app.get("/otp", response_class=HTMLResponse)
def otp_page(request: Request):
    return templates.TemplateResponse("otp.html", {"request": request, "app_name": settings.APP_NAME})


@app.get("/forgot-password", response_class=HTMLResponse)
def forgot_password_page(request: Request):
    return templates.TemplateResponse("forgot_password.html", {"request": request, "app_name": settings.APP_NAME})


@app.get("/create-profile", response_class=HTMLResponse)
def create_profile_page(request: Request):
    return templates.TemplateResponse("create_profile.html", {"request": request, "app_name": settings.APP_NAME})


@app.get("/home", response_class=HTMLResponse)
def home_page(request: Request):
    return templates.TemplateResponse("home.html", {"request": request, "app_name": settings.APP_NAME})


@app.get("/search", response_class=HTMLResponse)
def search_page(request: Request):
    return templates.TemplateResponse("search.html", {"request": request, "app_name": settings.APP_NAME})


@app.get("/chats", response_class=HTMLResponse)
def chats_page(request: Request):
    return templates.TemplateResponse("chat_list.html", {"request": request, "app_name": settings.APP_NAME})


@app.get("/chat/{other_user_id}", response_class=HTMLResponse)
def chat_window_page(request: Request, other_user_id: str):
    return templates.TemplateResponse(
        "chat_window.html", {"request": request, "app_name": settings.APP_NAME, "other_user_id": other_user_id}
    )


@app.get("/profile", response_class=HTMLResponse)
def profile_page(request: Request):
    return templates.TemplateResponse("profile.html", {"request": request, "app_name": settings.APP_NAME})


@app.get("/settings", response_class=HTMLResponse)
def settings_page(request: Request):
    return templates.TemplateResponse("settings.html", {"request": request, "app_name": settings.APP_NAME})


@app.get("/admin", response_class=HTMLResponse)
def admin_page(request: Request):
    return templates.TemplateResponse("admin_dashboard.html", {"request": request, "app_name": settings.APP_NAME})


if __name__ == "__main__":
    import uvicorn
    # Binding 127.0.0.1 keeps it local for Termux/dev; set APP_ENV=production
    # and run via gunicorn/uvicorn behind Nginx for real deployments.
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=(settings.APP_ENV != "production"))
