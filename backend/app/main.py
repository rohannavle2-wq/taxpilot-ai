"""FastAPI application entry point."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import settings
from app.routers import auth, billing, chat, contact, documents, invoices, meta, reports, tax, transactions

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("taxpilot")

app = FastAPI(
    title="TaxPilot AI",
    version="0.1.0",
    description="AI accounting and India taxation for individuals, freelancers and small businesses.",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
    max_age=600,
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
    if settings.env == "production":
        response.headers.setdefault(
            "Strict-Transport-Security", "max-age=31536000; includeSubDomains; preload"
        )
    return response


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    """Flatten pydantic errors into something a form can show next to a field."""
    fields = []
    for error in exc.errors():
        loc = [str(p) for p in error.get("loc", []) if p not in ("body", "query", "path")]
        fields.append({"field": ".".join(loc) or "request", "message": error.get("msg", "Invalid value")})
    return JSONResponse(
        status_code=422,
        content={"error": "validation_failed", "message": fields[0]["message"] if fields else "Invalid input",
                 "fields": fields},
    )


@app.exception_handler(StarletteHTTPException)
async def http_handler(request: Request, exc: StarletteHTTPException):
    detail = exc.detail
    if isinstance(detail, dict):
        return JSONResponse(status_code=exc.status_code, content={"error": "request_failed", **detail})
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": "request_failed", "message": str(detail)},
        headers=getattr(exc, "headers", None),
    )


for module in (auth, transactions, invoices, reports, tax, chat, documents, contact, billing, meta):
    app.include_router(module.router)


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.env == "production" and settings.secret_key.startswith("dev-insecure-"):
        raise RuntimeError(
            "Refusing to start in production with a generated SECRET_KEY. "
            "Set SECRET_KEY (and FIELD_ENCRYPTION_KEY) in the environment."
        )
    log.info(
        "TaxPilot starting · env=%s · db=%s · ai=%s",
        settings.env,
        "postgres" if not settings.is_sqlite else "sqlite",
        "on" if settings.ai_configured else "off",
    )
    yield


app.router.lifespan_context = lifespan


# --- serve the built frontend in production/preview --------------------------
DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if not DIST.exists():
    # A fresh clone has no compiled frontend (dist/ is git-ignored). Say so on
    # the root URL instead of returning a bare 404 that looks like a broken app.
    from fastapi.responses import HTMLResponse

    @app.get("/", include_in_schema=False)
    def frontend_not_built() -> HTMLResponse:
        return HTMLResponse(
            """<!doctype html><html lang="en-IN"><head><meta charset="utf-8">
<title>TaxPilot AI — frontend not built yet</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>body{font-family:system-ui,sans-serif;background:#F2F5F9;color:#0B2545;
margin:0;display:grid;place-items:center;min-height:100vh;padding:24px}
.card{background:#fff;border:1px solid #E2E8F0;border-radius:14px;padding:32px;
max-width:560px;box-shadow:0 8px 24px -12px rgba(11,37,69,.18)}
code{background:#F2F5F9;padding:2px 6px;border-radius:6px;font-size:13px}
pre{background:#0B2545;color:#D6F2EA;padding:14px;border-radius:10px;overflow:auto;font-size:13px}
a{color:#1B998B}</style></head><body><div class="card">
<h1 style="margin:0 0 8px;font-size:20px">The API is running — the web app isn't built yet</h1>
<p style="color:#2E4B72;line-height:1.6;margin:0 0 16px">This checkout has no
<code>frontend/dist</code>. Build it once and this page becomes the app.</p>
<pre>cd frontend
npm install
npm run build</pre>
<p style="color:#2E4B72;line-height:1.6;margin:16px 0 0">Then reload. For hot
reload instead, run <code>npm run dev</code> and open port 5173.</p>
<p style="margin:16px 0 0;font-size:13px"><a href="/api/docs">API docs</a> ·
<a href="/api/meta/health">Health</a></p></div></body></html>"""
        )


if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{full_path:path}")
    async def spa(full_path: str):
        # Never let the SPA shell swallow an unknown API route: a client must
        # get a JSON 404, not HTML with a 200.
        if full_path == "api" or full_path.startswith("api/"):
            return JSONResponse(
                status_code=404, content={"error": "not_found", "message": "No such API endpoint"}
            )
        candidate = DIST / full_path
        if full_path and candidate.is_file() and candidate.resolve().is_relative_to(DIST.resolve()):
            return FileResponse(candidate)
        return FileResponse(DIST / "index.html")
