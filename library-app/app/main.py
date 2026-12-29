"""FastAPI entrypoint for the standalone Open Voices Library App prototype."""

from __future__ import annotations

import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any
from urllib.parse import quote

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, Response, status
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.auth import (
    SESSION_COOKIE_NAME,
    authenticate_user,
    extract_token,
    logout_session,
    register_user,
    resolve_user,
    safe_next_url,
)
from app.config import Settings, get_settings
from app.database import AGE_GROUP_RANGES, get_clips, get_connection, get_listable_voice, get_recording_script, init_db, utc_now_iso
from app.licensing import get_licence, issue_licence, list_licences_for_holder
from app.mcp_server import handle_mcp_request, query_regions, query_voices
from app.database import LISTABLE_SQL
from app.models import (
    LicenceOut,
    LoginRequest,
    LoginResponse,
    MinuteBalanceOut,
    MinutePurchaseRequest,
    RegionOut,
    RegisterRequest,
    RenderOut,
    RenderRequest,
    SamplePurchaseOut,
    UserOut,
    VoiceOut,
)
from app.renderer import get_renderer
from app.x402 import (
    PaymentRequirement,
    attach_payment_response_header,
    build_402_response,
    verify_and_record_x402_payment,
)

APP_DIR = Path(__file__).resolve().parent


def _voice_to_out(v: dict[str, Any], conn) -> VoiceOut:
    return VoiceOut(
        id=v["id"],
        sample_id=v["sample_id"],
        name=v["name"],
        spoken_language=v["spoken_language"],
        spoken_language_iso639_3=v["spoken_language_iso639_3"],
        bcp47=v["bcp47"],
        bcp47_private_use=v["bcp47_private_use"],
        country=v["country"],
        country_iso3166=v["country_iso3166"],
        region=v["region"],
        pilot_role=v["pilot_role"],
        ethnic_group=v["ethnic_group"],
        gender=v["gender"],
        age_group=v["age_group"],
        age_range=AGE_GROUP_RANGES.get(v["age_group"], ""),
        city=v["city"],
        latitude=v["latitude"],
        longitude=v["longitude"],
        sample_duration_seconds=v["sample_duration_seconds"],
        sample_sha256=v["sample_sha256"],
        clips=get_clips(conn, v["id"]),
        consent_status=v["consent_status"],
        id_verification_status=v["id_verification_status"],
        approval_status=v["approval_status"],
        provenance=v.get("provenance", {}),
        licence_terms=v["licence_terms"],
        price_per_minute_usdc=v["price_per_minute_usdc"],
        sample_price_usdc=v["sample_price_usdc"],
        is_example_data=bool(v["is_example_data"]),
        preview_url=f"/api/v1/voices/{v['id']}/preview",
    )


def get_trending_data(conn):
    # Aggregate usage per ethnic group
    rows = conn.execute(
        """
        SELECT v.ethnic_group,
               SUM(usage.renders) as renders,
               SUM(usage.minute_purchases) as minute_purchases,
               SUM(usage.sample_purchases) as sample_purchases
        FROM voices v
        LEFT JOIN (
            SELECT voice_id, COUNT(*) as renders, 0 as minute_purchases, 0 as sample_purchases FROM renders GROUP BY voice_id
            UNION ALL
            SELECT CAST(SUBSTR(resource_id, INSTR(resource_id, ':') + 1) AS TEXT) as voice_id, 0, COUNT(*), 0 FROM x402_payments WHERE resource_type = 'rendering_minutes' GROUP BY voice_id
            UNION ALL
            SELECT voice_id, 0, 0, COUNT(*) FROM licences WHERE licence_type = 'sample' GROUP BY voice_id
        ) usage ON v.id = usage.voice_id
        GROUP BY v.ethnic_group
        """
    ).fetchall()

    results = []
    for row in rows:
        renders = row["renders"] or 0
        minute_purchases = row["minute_purchases"] or 0
        sample_purchases = row["sample_purchases"] or 0
        total = renders + minute_purchases + sample_purchases
        if total > 0:
            results.append({
                "ethnic_group": row["ethnic_group"],
                "uses": total,
                "renders": renders,
                "minute_purchases": minute_purchases,
                "sample_purchases": sample_purchases
            })
    return sorted(results, key=lambda x: x["uses"], reverse=True)

def create_app() -> FastAPI:
    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        settings = get_settings()
        init_db(settings.database_path, settings.audio_storage_dir)
        yield

    app = FastAPI(
        title="Open Voices Library App",
        version="0.1.0",
        description=(
            "Standalone Open Voices Library App prototype: a catalogue of English speech spoken with the "
            "accent of specific ethnic groups. Filter by ethnic group, gender, age "
            "and country, explore country coverage on a map, buy rendering minutes per voice, "
            "render pasted English scripts, "
            "and purchase voice samples & licences via REST API, MCP, and x402 (USDC on Base Sepolia testnet)."
        ),
        lifespan=lifespan,
    )

    app.mount("/static", StaticFiles(directory=str(APP_DIR / "static")), name="static")
    templates = Jinja2Templates(directory=str(APP_DIR / "templates"))

    def get_db():
        settings = get_settings()
        conn = get_connection(settings.database_path)
        try:
            yield conn
        finally:
            conn.close()

    def _is_https(request: Request) -> bool:
        return request.url.scheme == 'https' or request.headers.get('x-forwarded-proto', '').split(',')[0].strip().lower() == 'https'

    def _set_session_cookie(response: Response, request: Request, token: str) -> None:
        response.set_cookie(key=SESSION_COOKIE_NAME, value=token, httponly=True, samesite='lax', secure=_is_https(request), max_age=60 * 60 * 24 * 7)

    def get_optional_user(token: str | None = Depends(extract_token), conn=Depends(get_db)) -> dict[str, Any] | None:
        return resolve_user(conn, token)

    def get_current_user(
        token: str | None = Depends(extract_token),
        conn=Depends(get_db),
    ) -> dict[str, Any]:
        user = resolve_user(conn, token)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required. Sign in via POST /api/v1/auth/login.",
            )
        return user

    @app.get("/api/v1/recording-script")
    def api_recording_script(conn=Depends(get_db)):
        return get_recording_script(conn)

    @app.get("/api/v1/trending", tags=["catalogue"])
    def api_trending(conn=Depends(get_db)):
        return get_trending_data(conn)

    # ── Web UI ──────────────────────────────────────────────────────────
    @app.get("/docs/library", response_class=HTMLResponse, include_in_schema=False)
    def docs_library(request: Request, conn=Depends(get_db), user=Depends(get_optional_user)):
        settings = get_settings()
        return templates.TemplateResponse(
            request=request,
            name="docs.html",
            context={
                "app_title": settings.app_title,
                "user": user,
                "x402_network": settings.x402_network,
                "x402_network_name": settings.x402_network_name,
                "x402_usdc_asset": settings.x402_usdc_asset,
                "x402_pay_to": settings.x402_pay_to,
                "recording_script": get_recording_script(conn),
            },
        )

    @app.get("/docs/recording-script", response_class=HTMLResponse, include_in_schema=False)
    def docs_recording_script(request: Request, conn=Depends(get_db), user=Depends(get_optional_user)):
        settings = get_settings()
        return templates.TemplateResponse(
            request=request,
            name="recording_script.html",
            context={
                "app_title": settings.app_title,
                "user": user,
                "recording_script": get_recording_script(conn),
            },
        )

    @app.get("/", response_class=HTMLResponse, include_in_schema=False)
    def index(request: Request, conn=Depends(get_db), user=Depends(get_optional_user)):
        settings = get_settings()
        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context={
                "app_title": settings.app_title,
                "user": user,
                "x402_network": settings.x402_network,
                "x402_network_name": settings.x402_network_name,
                "x402_usdc_asset": settings.x402_usdc_asset,
                "x402_pay_to": settings.x402_pay_to,
                "renderer_backend": settings.renderer_backend,
                "trending": get_trending_data(conn),
                "age_group_ranges": AGE_GROUP_RANGES,
            },
        )

    @app.get("/signin", response_class=HTMLResponse, include_in_schema=False)
    def signin(request: Request, next: str | None = Query(default=None), mode: str = Query(default='signin'), user=Depends(get_optional_user)):
        settings = get_settings()
        next_url = safe_next_url(next, '/dashboard')
        if user is not None:
            return RedirectResponse(url=next_url, status_code=302)
        return templates.TemplateResponse(request=request, name="signin.html", context={"app_title": settings.app_title, "user": None, "next_url": next_url, "mode": ('signup' if mode == 'signup' else 'signin')})

    @app.get("/dashboard", response_class=HTMLResponse, include_in_schema=False)
    def dashboard(request: Request, voice: str | None = Query(default=None), user=Depends(get_optional_user)):
        settings = get_settings()
        if user is None:
            target = f'/dashboard?voice={quote(voice, safe="")}' if voice else '/dashboard'
            return RedirectResponse(url=f'/signin?next={quote(target, safe="")}', status_code=302)
        return templates.TemplateResponse(request=request, name="dashboard.html", context={"app_title": settings.app_title, "user": user, "selected_voice": voice or '', "renderer_backend": settings.renderer_backend})

    @app.get("/purchase", response_class=HTMLResponse, include_in_schema=False)
    def purchase(request: Request, voice: str | None = Query(default=None), user=Depends(get_optional_user)):
        settings = get_settings()
        if user is None:
            target = f'/purchase?voice={quote(voice, safe="")}' if voice else '/purchase'
            return RedirectResponse(url=f'/signin?next={quote(target, safe="")}', status_code=302)
        return templates.TemplateResponse(request=request, name="purchase.html", context={"app_title": settings.app_title, "user": user, "selected_voice": voice or '', "x402_network": settings.x402_network, "x402_network_name": settings.x402_network_name, "x402_usdc_asset": settings.x402_usdc_asset, "x402_pay_to": settings.x402_pay_to, "allow_stub_checkout": settings.allow_stub_checkout})
    @app.get("/health", tags=["system"])
    def health():
        settings = get_settings()
        return {
            "status": "ok",
            "service": "open-voices-library-app",
            "standalone": True,
            "renderer_backend": settings.renderer_backend,
            "x402_network": settings.x402_network,
            "x402_verify_mode": settings.x402_verify_mode,
        }

    @app.get("/api/v1/x402/config", tags=["x402"])
    def x402_config():
        settings = get_settings()
        return {
            "network": settings.x402_network,
            "network_name": settings.x402_network_name,
            "usdc_asset": settings.x402_usdc_asset,
            "pay_to": settings.x402_pay_to,
            "sample_price_usdc": settings.x402_sample_price_usdc,
            "minute_price_usdc": settings.x402_minute_price_usdc,
            "verify_mode": settings.x402_verify_mode,
            "allow_stub_checkout": settings.allow_stub_checkout,
            "testnet_only": True,
        }

    # ── Auth ────────────────────────────────────────────────────────────
    @app.post('/api/v1/auth/register', response_model=LoginResponse, status_code=201, tags=['auth'])
    def register(body: RegisterRequest, request: Request, response: Response, conn=Depends(get_db)):
        user, token = register_user(conn, body.email, body.password, body.display_name)
        _set_session_cookie(response, request, token)
        return LoginResponse(user=UserOut(**user), session_token=token)

    @app.post("/api/v1/auth/login", response_model=LoginResponse, tags=["auth"])
    def login(body: LoginRequest, request: Request, response: Response, conn=Depends(get_db)):
        user, token = authenticate_user(conn, body.email, body.password)
        _set_session_cookie(response, request, token)
        return LoginResponse(user=UserOut(**user), session_token=token)

    @app.post("/api/v1/auth/logout", tags=["auth"])
    def logout(
        request: Request,
        response: Response,
        token: str | None = Depends(extract_token),
        conn=Depends(get_db),
    ):
        logout_session(conn, token)
        response.delete_cookie(SESSION_COOKIE_NAME, secure=_is_https(request))
        return {"status": "logged_out"}

    @app.get("/api/v1/auth/me", response_model=UserOut, tags=["auth"])
    def me(user: dict[str, Any] = Depends(get_current_user)):
        return UserOut(**user)

    # ── Catalogue & Regions ─────────────────────────────────────────────
    @app.get("/api/v1/voices", response_model=list[VoiceOut], tags=["catalogue"])
    def list_voices(
        request: Request,
        ethnic_group: str | None = Query(default=None, description="Ethnic group (e.g. Bemba, Kikuyu)"),
        gender: str | None = Query(default=None, description="female or male"),
        age_group: str | None = Query(default=None, description="child, teen, young-adult, adult, middle-age or old"),
        country: str | None = Query(default=None, description="Country name or ISO 3166-1 alpha-2 code (e.g. Zambia, ZM)"),
        conn=Depends(get_db),
    ):
        """List approved sample sets of English spoken with an ethnic group's accent."""
        unsupported = sorted(set(request.query_params) - {"ethnic_group", "gender", "age_group", "country"})
        if unsupported:
            raise HTTPException(
                status_code=422,
                detail=(
                    f"Unsupported filter(s): {', '.join(unsupported)}. "
                    "Use ethnic_group, gender, age_group and country."
                ),
            )
        rows = query_voices(
            conn,
            ethnic_group=ethnic_group,
            gender=gender,
            age_group=age_group,
            country=country,
        )
        return [_voice_to_out(r, conn) for r in rows]

    @app.get("/api/v1/voices/{voice_id}", response_model=VoiceOut, tags=["catalogue"])
    def get_voice(voice_id: str, conn=Depends(get_db)):
        row = get_listable_voice(conn, voice_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Sample set not found or not approved.")
        return _voice_to_out(row, conn)

    @app.get("/api/v1/voices/{voice_id}/preview", tags=["catalogue"])
    def voice_preview(voice_id: str, conn=Depends(get_db)):
        row = get_listable_voice(conn, voice_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Sample set not found or not approved.")
        path = Path(row["sample_audio_path"])
        if not path.exists():
            raise HTTPException(status_code=404, detail="Sample preview audio missing.")
        return FileResponse(path, media_type="audio/wav", filename=f"{voice_id}-preview.wav")

    @app.get("/api/v1/voices/{voice_id}/clips/{clip_length}/preview", tags=["catalogue"])
    def clip_preview(voice_id: str, clip_length: str, conn=Depends(get_db)):
        if get_listable_voice(conn, voice_id) is None:
            raise HTTPException(status_code=404, detail="Sample set not found or not approved.")
        row = conn.execute(
            "SELECT audio_path FROM clips WHERE voice_id = ? AND clip_length = ?",
            (voice_id, clip_length),
        ).fetchone()
        if row is None or not Path(row["audio_path"]).exists():
            raise HTTPException(status_code=404, detail="Clip not found. Use 30s, 1min or 3min.")
        return FileResponse(row["audio_path"], media_type="audio/wav", filename=f"{voice_id}-{clip_length}-preview.wav")

    @app.get("/api/v1/regions", response_model=list[RegionOut], tags=["catalogue"])
    def list_regions(conn=Depends(get_db)):
        """Catalogue coverage by country and region (approved sets only)."""
        return [RegionOut(**r) for r in query_regions(conn)]

    # ── Rendering Minutes (Per Voice) ───────────────────────────────────
    @app.get("/api/v1/minutes", response_model=list[MinuteBalanceOut], tags=["minutes"])
    def list_minute_balances(
        user: dict[str, Any] = Depends(get_current_user),
        conn=Depends(get_db),
    ):
        rows = conn.execute(
            """
            SELECT mb.voice_id, v.name AS voice_name, v.ethnic_group, v.country, mb.minutes_remaining, mb.updated_at
            FROM minute_balances mb
            JOIN voices v ON v.id = mb.voice_id
            WHERE mb.user_id = ?
            ORDER BY v.country ASC, v.ethnic_group ASC, v.name ASC
            """,
            (user["id"],),
        ).fetchall()
        return [MinuteBalanceOut(**dict(r)) for r in rows]

    @app.post("/api/v1/voices/{voice_id}/minutes/purchase", tags=["minutes", "x402"])
    def purchase_minutes(
        voice_id: str,
        body: MinutePurchaseRequest,
        response: Response,
        x_payment: str | None = Header(default=None, alias="X-PAYMENT"),
        payment_signature: str | None = Header(default=None, alias="PAYMENT-SIGNATURE"),
        user: dict[str, Any] = Depends(get_current_user),
        conn=Depends(get_db),
    ):
        settings = get_settings()
        voice = get_listable_voice(conn, voice_id)
        if voice is None:
            raise HTTPException(status_code=404, detail="Sample set not found or not approved.")

        total_usdc = round(float(voice["price_per_minute_usdc"]) * body.minutes, 6)
        raw_payment = x_payment or payment_signature

        if body.checkout_mode == "x402" or raw_payment is not None:
            req = PaymentRequirement(
                resource=f"/api/v1/voices/{voice_id}/minutes/purchase",
                description=f"Purchase {body.minutes} rendering minute(s) for {voice['name']} ({voice['ethnic_group']} English, {voice['country']})",
                amount_usdc=total_usdc,
                amount_atomic=str(int(round(total_usdc * 1_000_000))),
                network=settings.x402_network,
                network_name=settings.x402_network_name,
                asset=settings.x402_usdc_asset,
                pay_to=settings.x402_pay_to,
            )
            if not raw_payment:
                return build_402_response(req)
            try:
                payment = verify_and_record_x402_payment(
                    conn=conn,
                    settings=settings,
                    raw_header=raw_payment,
                    requirement=req,
                    resource_type="rendering_minutes",
                    resource_id=f"{user['id']}:{voice_id}",
                )
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
            payment_ref = payment.payment_id
            attach_payment_response_header(response, payment)
            payment_method = f"x402 ({settings.x402_network_name}, mode={settings.x402_verify_mode})"
        elif body.checkout_mode == "stub":
            if not settings.allow_stub_checkout:
                raise HTTPException(
                    status_code=400,
                    detail="Stubbed checkout is disabled; use checkout_mode='x402'.",
                )
            payment_ref = f"stub_chk_{uuid.uuid4().hex[:12]}"
            payment_method = "prototype-stub-checkout (no real payment processed)"
        else:
            raise HTTPException(status_code=400, detail="checkout_mode must be 'stub' or 'x402'.")

        now = utc_now_iso()
        conn.execute(
            """
            INSERT INTO minute_balances (user_id, voice_id, minutes_remaining, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id, voice_id) DO UPDATE SET
                minutes_remaining = ROUND(minutes_remaining + excluded.minutes_remaining, 4),
                updated_at = excluded.updated_at
            """,
            (user["id"], voice_id, round(body.minutes, 4), now),
        )
        conn.commit()
        bal = conn.execute(
            "SELECT minutes_remaining, updated_at FROM minute_balances WHERE user_id = ? AND voice_id = ?",
            (user["id"], voice_id),
        ).fetchone()
        return {
            "voice_id": voice_id,
            "voice_name": voice["name"],
            "minutes_purchased": body.minutes,
            "minutes_remaining": bal["minutes_remaining"],
            "total_usdc": total_usdc,
            "payment_ref": payment_ref,
            "payment_method": payment_method,
            "updated_at": bal["updated_at"],
        }

    # ── Script Rendering ────────────────────────────────────────────────
    @app.post("/api/v1/renders", response_model=RenderOut, tags=["rendering"])
    def render_script(
        body: RenderRequest,
        user: dict[str, Any] = Depends(get_current_user),
        conn=Depends(get_db),
    ):
        settings = get_settings()
        voice = get_listable_voice(conn, body.voice_id)
        if voice is None:
            raise HTTPException(status_code=404, detail="Sample set not found or not approved.")

        bal_row = conn.execute(
            "SELECT minutes_remaining FROM minute_balances WHERE user_id = ? AND voice_id = ?",
            (user["id"], body.voice_id),
        ).fetchone()
        available_minutes = float(bal_row["minutes_remaining"]) if bal_row else 0.0
        if available_minutes <= 0:
            raise HTTPException(
                status_code=402,
                detail="No rendering minutes available for this voice. Purchase minutes first.",
            )

        renderer = get_renderer(settings.renderer_backend)
        result = renderer.render(
            script_text=body.script_text,
            voice_id=voice["id"],
            language_code="eng",
            base_pitch_hz=float(voice["base_pitch_hz"]),
        )
        minutes_needed = round(result.duration_seconds / 60.0, 4)
        if available_minutes < minutes_needed:
            raise HTTPException(
                status_code=402,
                detail=(
                    f"Insufficient rendering minutes for {voice['name']}: "
                    f"need {minutes_needed:.4f} min ({result.duration_seconds}s), "
                    f"have {available_minutes:.4f} min."
                ),
            )

        render_id = f"rnd_{uuid.uuid4().hex[:12]}"
        renders_dir = settings.audio_storage_dir / "renders"
        renders_dir.mkdir(parents=True, exist_ok=True)
        audio_path = renders_dir / f"{render_id}.wav"
        audio_path.write_bytes(result.audio_bytes)

        now = utc_now_iso()
        new_balance = round(available_minutes - minutes_needed, 4)
        conn.execute(
            """
            UPDATE minute_balances
            SET minutes_remaining = ?, updated_at = ?
            WHERE user_id = ? AND voice_id = ?
            """,
            (new_balance, now, user["id"], voice["id"]),
        )

        licence = issue_licence(
            conn,
            licence_type="render",
            voice_id=voice["id"],
            holder_id=user["id"],
            content_sha256=result.sha256_hash,
            terms=voice["licence_terms"],
            payment_ref=f"minutes:{minutes_needed:.4f}m",
            metadata={
                "render_id": render_id,
                "duration_seconds": result.duration_seconds,
                "renderer_name": result.renderer_name,
                "is_stub_renderer": result.is_stub,
                "rendered_language": "en",
                "accent": f"{voice['ethnic_group']} English ({voice['country']})",
                "sample_id": voice["sample_id"],
                "licence_model": "buyout",
                "user_email": user["email"],
            },
        )

        conn.execute(
            """
            INSERT INTO renders (
                id, user_id, voice_id, script_text, audio_path, content_type,
                duration_seconds, minutes_deducted, sha256_hash, renderer_name,
                licence_id, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                render_id,
                user["id"],
                voice["id"],
                body.script_text,
                str(audio_path),
                result.content_type,
                result.duration_seconds,
                minutes_needed,
                result.sha256_hash,
                result.renderer_name,
                licence["id"],
                now,
            ),
        )
        conn.commit()

        return RenderOut(
            id=render_id,
            voice_id=voice["id"],
            voice_name=voice["name"],
            accent=f"{voice['ethnic_group']} English ({voice['country']})",
            script_text=body.script_text,
            duration_seconds=result.duration_seconds,
            minutes_deducted=minutes_needed,
            minutes_remaining=new_balance,
            sha256_hash=result.sha256_hash,
            renderer_name=result.renderer_name,
            is_stub_renderer=result.is_stub,
            audio_url=f"/api/v1/renders/{render_id}/audio",
            licence=LicenceOut(**licence),
            created_at=now,
        )

    @app.get("/api/v1/renders", response_model=list[RenderOut], tags=["rendering"])
    def list_renders(
        user: dict[str, Any] = Depends(get_current_user),
        conn=Depends(get_db),
    ):
        rows = conn.execute(
            """
            SELECT r.*, v.name AS voice_name, v.ethnic_group, v.country, COALESCE(mb.minutes_remaining, 0.0) AS minutes_remaining
            FROM renders r
            JOIN voices v ON v.id = r.voice_id
            LEFT JOIN minute_balances mb ON mb.user_id = r.user_id AND mb.voice_id = r.voice_id
            WHERE r.user_id = ?
            ORDER BY r.created_at DESC
            """,
            (user["id"],),
        ).fetchall()
        out: list[RenderOut] = []
        for r in rows:
            lic = get_licence(conn, r["licence_id"])
            out.append(
                RenderOut(
                    id=r["id"],
                    voice_id=r["voice_id"],
                    voice_name=r["voice_name"],
                    accent=f"{r['ethnic_group']} English ({r['country']})",
                    script_text=r["script_text"],
                    duration_seconds=r["duration_seconds"],
                    minutes_deducted=r["minutes_deducted"],
                    minutes_remaining=r["minutes_remaining"],
                    sha256_hash=r["sha256_hash"],
                    renderer_name=r["renderer_name"],
                    is_stub_renderer="stub" in r["renderer_name"],
                    audio_url=f"/api/v1/renders/{r['id']}/audio",
                    licence=LicenceOut(**lic),
                    created_at=r["created_at"],
                )
            )
        return out

    @app.get("/api/v1/renders/{render_id}/audio", tags=["rendering"])
    def download_render_audio(render_id: str, conn=Depends(get_db)):
        row = conn.execute("SELECT audio_path, content_type FROM renders WHERE id = ?", (render_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Render not found.")
        path = Path(row["audio_path"])
        if not path.exists():
            raise HTTPException(status_code=404, detail="Rendered audio file missing.")
        return FileResponse(path, media_type=row["content_type"], filename=f"{render_id}.wav")

    # ── Agent / x402 Sample & Licence Purchases ─────────────────────────
    @app.post("/api/v1/voices/{voice_id}/sample/purchase", tags=["x402", "licences"])
    def purchase_voice_sample(
        voice_id: str,
        response: Response,
        x_payment: str | None = Header(default=None, alias="X-PAYMENT"),
        payment_signature: str | None = Header(default=None, alias="PAYMENT-SIGNATURE"),
        token: str | None = Depends(extract_token),
        conn=Depends(get_db),
    ):
        settings = get_settings()
        voice = get_listable_voice(conn, voice_id)
        if voice is None:
            raise HTTPException(status_code=404, detail="Sample set not found or not approved.")

        price = float(voice["sample_price_usdc"])
        req = PaymentRequirement(
            resource=f"/api/v1/voices/{voice_id}/sample/purchase",
            description=f"Open Voices sample & licence: {voice['name']} ({voice['ethnic_group']} English, {voice['country']})",
            amount_usdc=price,
            amount_atomic=str(int(round(price * 1_000_000))),
            network=settings.x402_network,
            network_name=settings.x402_network_name,
            asset=settings.x402_usdc_asset,
            pay_to=settings.x402_pay_to,
        )

        raw_payment = x_payment or payment_signature
        if not raw_payment:
            return build_402_response(req)

        try:
            payment = verify_and_record_x402_payment(
                conn=conn,
                settings=settings,
                raw_header=raw_payment,
                requirement=req,
                resource_type="voice_sample",
                resource_id=voice["id"],
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        user = resolve_user(conn, token)
        holder_id = user["id"] if user else payment.payer_address
        licence = issue_licence(
            conn,
            licence_type="sample",
            voice_id=voice["id"],
            holder_id=holder_id,
            content_sha256=voice["sample_sha256"],
            terms=voice["licence_terms"],
            payment_ref=payment.payment_id,
            metadata={
                "via": "rest-x402",
                "network": payment.network,
                "tx_reference": payment.tx_reference,
                "amount_usdc": payment.amount_usdc,
                "payer": payment.payer_address,
                "sample_id": voice["sample_id"],
                "licence_model": "buyout",
            },
        )
        attach_payment_response_header(response, payment)
        return SamplePurchaseOut(
            voice_id=voice["id"],
            sample_id=voice["sample_id"],
            voice_name=voice["name"],
            ethnic_group=voice["ethnic_group"],
            country=voice["country"],
            bcp47=voice["bcp47"],
            clips=get_clips(conn, voice["id"]),
            sample_url=f"/api/v1/voices/{voice['id']}/sample?licence_id={licence['id']}",
            sample_sha256=voice["sample_sha256"],
            payment_ref=payment.payment_id,
            network=payment.network,
            amount_usdc=payment.amount_usdc,
            licence=LicenceOut(**licence),
        )

    @app.get("/api/v1/voices/{voice_id}/sample", tags=["x402", "licences"])
    def download_licensed_sample(
        voice_id: str,
        licence_id: str | None = Query(default=None),
        conn=Depends(get_db),
    ):
        settings = get_settings()
        voice = get_listable_voice(conn, voice_id)
        if voice is None:
            raise HTTPException(status_code=404, detail="Sample set not found or not approved.")

        if licence_id:
            lic = get_licence(conn, licence_id)
            if lic and lic["voice_id"] == voice_id and lic["licence_type"] == "sample":
                path = Path(voice["sample_audio_path"])
                return FileResponse(path, media_type="audio/wav", filename=f"{voice_id}-licensed.wav")

        price = float(voice["sample_price_usdc"])
        req = PaymentRequirement(
            resource=f"/api/v1/voices/{voice_id}/sample/purchase",
            description=f"Open Voices sample & licence: {voice['name']} ({voice['ethnic_group']} English, {voice['country']})",
            amount_usdc=price,
            amount_atomic=str(int(round(price * 1_000_000))),
            network=settings.x402_network,
            network_name=settings.x402_network_name,
            asset=settings.x402_usdc_asset,
            pay_to=settings.x402_pay_to,
        )
        return build_402_response(req)

    # ── Licences ────────────────────────────────────────────────────────
    @app.get("/api/v1/licences", response_model=list[LicenceOut], tags=["licences"])
    def list_my_licences(
        user: dict[str, Any] = Depends(get_current_user),
        conn=Depends(get_db),
    ):
        return [LicenceOut(**l) for l in list_licences_for_holder(conn, user["id"])]

    @app.get("/api/v1/licences/{licence_id}", response_model=LicenceOut, tags=["licences"])
    def inspect_licence(licence_id: str, conn=Depends(get_db)):
        lic = get_licence(conn, licence_id)
        if lic is None:
            raise HTTPException(status_code=404, detail="Licence not found.")
        return LicenceOut(**lic)

    # ── MCP Endpoint (Streamable HTTP / JSON-RPC) ───────────────────────
    @app.post("/mcp", tags=["mcp"])
    async def mcp_endpoint(request: Request, conn=Depends(get_db)):
        settings = get_settings()
        try:
            payload = await request.json()
        except Exception:
            return JSONResponse(
                status_code=400,
                content={"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}},
            )
        resp = handle_mcp_request(payload, conn, settings)
        if resp is None:
            return Response(status_code=204)
        return JSONResponse(content=resp)

    return app


app = create_app()
