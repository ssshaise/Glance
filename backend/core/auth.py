"""Supabase Cloud Authentication integration for Glance.

Calls Supabase GoTrue REST endpoints directly via httpx and keeps user sessions
encrypted in Electron safeStorage (DPAPI) rather than plaintext disk files.
"""

from __future__ import annotations

import json
from typing import Any, Dict, Optional, Tuple
import httpx

from config import get_settings, get_settings_manager


def _get_supabase_config() -> Tuple[str, str]:
    settings = get_settings()
    url = (settings.supabase_url or "").strip().rstrip("/")
    for suffix in ("/rest/v1", "/auth/v1"):
        if url.endswith(suffix):
            url = url[: -len(suffix)]
    anon_key = (settings.supabase_anon_key or "").strip()
    return url, anon_key


def is_supabase_configured() -> bool:
    url, anon_key = _get_supabase_config()
    return bool(url.startswith("http") and anon_key)


def normalize_supabase_user(raw: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not raw or not isinstance(raw, dict):
        return None
    meta = raw.get("user_metadata") or {}
    app_meta = raw.get("app_metadata") or {}
    return {
        "id": raw.get("id", ""),
        "email": raw.get("email", ""),
        "full_name": meta.get("full_name") or meta.get("name") or "",
        "avatar_url": meta.get("avatar_url") or meta.get("picture") or "",
        "provider": app_meta.get("provider") or "email",
    }


def has_ready_ai_provider() -> bool:
    """Returns True if the active user already has a local LLM or API key ready."""
    mgr = get_settings_manager()
    settings = mgr.settings
    user_id = mgr.get_active_user_id()

    if user_id:
        if user_id in (settings.onboarded_users or []):
            return True
        for p in ("gemini", "groq", "openai", "anthropic"):
            if mgr.get_api_key(p):
                return True
        return False

    if settings.onboarding_completed:
        return True
    active = settings.active_provider
    if active in ("ollama", "local_openai"):
        return True
    for p in ("gemini", "groq", "openai", "anthropic"):
        if mgr.get_api_key(p):
            return True
    return False


def _auth_headers(anon_key: str, bearer: Optional[str] = None) -> Dict[str, str]:
    headers = {
        "apikey": anon_key,
        "Content-Type": "application/json",
    }
    if bearer:
        headers["Authorization"] = f"Bearer {bearer}"
    return headers


def _extract_error_message(res: httpx.Response) -> str:
    try:
        data = res.json()
        return (
            data.get("error_description")
            or data.get("msg")
            or data.get("message")
            or data.get("error")
            or f"Auth request failed ({res.status_code})"
        )
    except Exception:
        return f"Auth request failed ({res.status_code})"


async def supabase_sign_up(email: str, password: str, full_name: str = "") -> Dict[str, Any]:
    url, anon_key = _get_supabase_config()
    if not is_supabase_configured():
        raise ValueError("Supabase URL and Anon Key are not configured.")

    payload: Dict[str, Any] = {"email": email.strip(), "password": password}
    if full_name.strip():
        payload["data"] = {"full_name": full_name.strip()}

    async with httpx.AsyncClient(timeout=15.0) as client:
        res = await client.post(
            f"{url}/auth/v1/signup",
            headers=_auth_headers(anon_key),
            json=payload,
        )
    if res.status_code >= 400:
        raise ValueError(_extract_error_message(res))

    data = res.json()
    access_token = data.get("access_token") or ""
    refresh_token = data.get("refresh_token") or ""
    raw_user = data.get("user") or (data if data.get("id") else None)
    user = normalize_supabase_user(raw_user)

    if access_token:
        get_settings_manager().inject_secrets({
            "SUPABASE_ACCESS_TOKEN": access_token,
            "SUPABASE_REFRESH_TOKEN": refresh_token,
            "SUPABASE_USER_JSON": json.dumps(user or {}),
        })
        return {
            "authenticated": True,
            "email_confirmation_required": False,
            "access_token": access_token,
            "refresh_token": refresh_token,
            "user": user,
            "needs_onboarding": not has_ready_ai_provider(),
        }

    # Email confirmation enabled on Supabase project
    return {
        "authenticated": False,
        "email_confirmation_required": True,
        "user": user,
        "needs_onboarding": not has_ready_ai_provider(),
    }


async def supabase_sign_in_password(email: str, password: str) -> Dict[str, Any]:
    url, anon_key = _get_supabase_config()
    if not is_supabase_configured():
        raise ValueError("Supabase URL and Anon Key are not configured.")

    async with httpx.AsyncClient(timeout=15.0) as client:
        res = await client.post(
            f"{url}/auth/v1/token?grant_type=password",
            headers=_auth_headers(anon_key),
            json={"email": email.strip(), "password": password},
        )
    if res.status_code >= 400:
        raise ValueError(_extract_error_message(res))

    data = res.json()
    access_token = data.get("access_token") or ""
    refresh_token = data.get("refresh_token") or ""
    user = normalize_supabase_user(data.get("user"))

    get_settings_manager().inject_secrets({
        "SUPABASE_ACCESS_TOKEN": access_token,
        "SUPABASE_REFRESH_TOKEN": refresh_token,
        "SUPABASE_USER_JSON": json.dumps(user or {}),
    })
    return {
        "authenticated": bool(access_token),
        "access_token": access_token,
        "refresh_token": refresh_token,
        "user": user,
        "needs_onboarding": not has_ready_ai_provider(),
    }


async def supabase_exchange_oauth(
    code: str = "",
    code_verifier: str = "",
    access_token: str = "",
    refresh_token: str = "",
) -> Dict[str, Any]:
    url, anon_key = _get_supabase_config()
    if not is_supabase_configured():
        raise ValueError("Supabase URL and Anon Key are not configured.")

    async with httpx.AsyncClient(timeout=15.0) as client:
        if code and code_verifier:
            res = await client.post(
                f"{url}/auth/v1/token?grant_type=pkce",
                headers=_auth_headers(anon_key),
                json={"auth_code": code, "code_verifier": code_verifier},
            )
            if res.status_code >= 400:
                raise ValueError(_extract_error_message(res))
            data = res.json()
            access_token = data.get("access_token") or ""
            refresh_token = data.get("refresh_token") or ""
            user = normalize_supabase_user(data.get("user"))
        elif access_token:
            res = await client.get(
                f"{url}/auth/v1/user",
                headers=_auth_headers(anon_key, bearer=access_token),
            )
            if res.status_code >= 400:
                raise ValueError(_extract_error_message(res))
            user = normalize_supabase_user(res.json())
        else:
            raise ValueError("Missing OAuth authorization code or token.")

    get_settings_manager().inject_secrets({
        "SUPABASE_ACCESS_TOKEN": access_token,
        "SUPABASE_REFRESH_TOKEN": refresh_token,
        "SUPABASE_USER_JSON": json.dumps(user or {}),
    })
    return {
        "authenticated": bool(access_token),
        "access_token": access_token,
        "refresh_token": refresh_token,
        "user": user,
        "needs_onboarding": not has_ready_ai_provider(),
    }


async def supabase_send_password_reset(email: str) -> None:
    url, anon_key = _get_supabase_config()
    if not is_supabase_configured():
        raise ValueError("Supabase URL and Anon Key are not configured.")

    async with httpx.AsyncClient(timeout=15.0) as client:
        res = await client.post(
            f"{url}/auth/v1/recover",
            headers=_auth_headers(anon_key),
            json={"email": email.strip()},
        )
    if res.status_code >= 400:
        raise ValueError(_extract_error_message(res))


async def supabase_sign_out() -> None:
    mgr = get_settings_manager()
    url, anon_key = _get_supabase_config()
    access_token = mgr.settings.supabase_access_token
    if url and anon_key and access_token:
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                await client.post(
                    f"{url}/auth/v1/logout",
                    headers=_auth_headers(anon_key, bearer=access_token),
                )
        except Exception:
            pass
    mgr.clear_auth_session()


async def get_auth_session_status() -> Dict[str, Any]:
    """Validates or refreshes cached Supabase session tokens and checks BYOK status."""
    mgr = get_settings_manager()
    settings = mgr.settings
    configured = is_supabase_configured()
    url, anon_key = _get_supabase_config()

    if not configured:
        return {
            "configured": False,
            "authenticated": False,
            "user": None,
            "needs_onboarding": not has_ready_ai_provider(),
            "active_provider": settings.active_provider,
            "supabase_url": url,
        }

    access_token = settings.supabase_access_token
    refresh_token = settings.supabase_refresh_token
    if not access_token and not refresh_token:
        return {
            "configured": True,
            "authenticated": False,
            "user": None,
            "needs_onboarding": not has_ready_ai_provider(),
            "active_provider": settings.active_provider,
            "supabase_url": url,
        }

    # Validate current token with Supabase (or refresh if expired)
    user: Optional[Dict[str, Any]] = None
    new_access = ""
    new_refresh = ""
    async with httpx.AsyncClient(timeout=10.0) as client:
        if access_token:
            try:
                res = await client.get(
                    f"{url}/auth/v1/user",
                    headers=_auth_headers(anon_key, bearer=access_token),
                )
                if res.status_code == 200:
                    user = normalize_supabase_user(res.json())
            except Exception:
                # Offline transient network error: trust locally decrypted session user if present
                if settings.supabase_user_json:
                    try:
                        user = json.loads(settings.supabase_user_json)
                    except Exception:
                        user = None

        if user is None and refresh_token:
            try:
                res = await client.post(
                    f"{url}/auth/v1/token?grant_type=refresh_token",
                    headers=_auth_headers(anon_key),
                    json={"refresh_token": refresh_token},
                )
                if res.status_code == 200:
                    data = res.json()
                    new_access = data.get("access_token") or ""
                    new_refresh = data.get("refresh_token") or refresh_token
                    user = normalize_supabase_user(data.get("user"))
                    if new_access:
                        mgr.inject_secrets({
                            "SUPABASE_ACCESS_TOKEN": new_access,
                            "SUPABASE_REFRESH_TOKEN": new_refresh,
                            "SUPABASE_USER_JSON": json.dumps(user or {}),
                        })
            except Exception:
                pass

    authenticated = bool(user and (access_token or new_access))
    if not authenticated and not refresh_token:
        mgr.clear_auth_session()

    return {
        "configured": True,
        "authenticated": authenticated,
        "user": user if authenticated else None,
        "refreshed": bool(new_access),
        "access_token": new_access or (access_token if authenticated else ""),
        "refresh_token": new_refresh or (refresh_token if authenticated else ""),
        "needs_onboarding": not has_ready_ai_provider(),
        "active_provider": settings.active_provider,
        "supabase_url": url,
    }
