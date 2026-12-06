"""Firestore-backed signup/login — each owner creates their own store."""

from __future__ import annotations

import re
import secrets
import time
import uuid
from typing import Any

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.core.db import get_doc, set_doc, utcnow
from app.core.security import hash_password, verify_password
from app.core.store_ctx import DEMO_STORE_ID, set_store_context

router = APIRouter(prefix="/api/auth", tags=["auth"])


class SignupBody(BaseModel):
    store_name: str = Field(min_length=2, max_length=80)
    full_name: str = Field(min_length=2, max_length=80)
    email: str
    password: str = Field(min_length=8, max_length=128)
    remember: bool = True
    city: str = "Lahore"


class LoginBody(BaseModel):
    email: str
    password: str
    remember: bool = True


class DemoBody(BaseModel):
    remember: bool = False


def _norm_email(email: str) -> str:
    return email.strip().lower()


def _valid_email(email: str) -> bool:
    return bool(re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email))


def hashlib_sha(value: str) -> str:
    import hashlib

    return hashlib.sha256(value.encode()).hexdigest()[:24]


def _store_public(store_id: str | None) -> dict[str, Any]:
    """Only Firestore facts — no invented store name."""
    if not store_id:
        return {
            "store_id": None,
            "store_name": None,
            "workspace": "unknown",
            "city": None,
        }
    store = get_doc("stores", store_id)
    workspace = "demo" if store_id == DEMO_STORE_ID else "store"
    if not store:
        return {
            "store_id": store_id,
            "store_name": store_id,
            "workspace": workspace,
            "city": None,
        }
    name = store.get("name")
    return {
        "store_id": store_id,
        "store_name": name if name else store_id,
        "workspace": "demo" if store.get("is_demo") or store_id == DEMO_STORE_ID else "store",
        "city": store.get("city"),
    }


def _user_payload(
    *,
    user_id: str,
    store_id: str,
    email: str,
    name: str,
    role: str,
    workspace: str | None = None,
) -> dict[str, Any]:
    meta = _store_public(store_id)
    if workspace:
        meta["workspace"] = workspace
    return {
        "id": user_id,
        "email": email,
        "name": name,
        "role": role,
        "store_id": store_id,
        "store_name": meta["store_name"],
        "workspace": meta["workspace"],
        "city": meta.get("city"),
    }


def _issue_session(
    *,
    user_id: str,
    store_id: str,
    email: str,
    name: str,
    role: str,
    remember: bool,
    workspace: str | None = None,
) -> dict[str, Any]:
    token = secrets.token_urlsafe(32)
    ttl = 60 * 60 * 24 * 30 if remember else 60 * 60 * 12
    ws = workspace or ("demo" if store_id == DEMO_STORE_ID else "store")
    set_doc(
        "sessions",
        token,
        {
            "user_id": user_id,
            "store_id": store_id,
            "email": email,
            "name": name,
            "role": role,
            "workspace": ws,
            "exp": time.time() + ttl,
            "remember": remember,
            "created_at": utcnow().isoformat(),
        },
        merge=False,
    )
    user = _user_payload(
        user_id=user_id,
        store_id=store_id,
        email=email,
        name=name,
        role=role,
        workspace=ws,
    )
    return {"token": token, "user": user, "expires_in": ttl}


def _ensure_seed_accounts() -> None:
    """Bootstrap manager account once if missing (for judges)."""
    s = get_settings()
    email = s.auth_manager_email.lower()
    uid = f"user_{hashlib_sha(email)}"
    if get_doc("users", uid):
        # Keep demo store doc present
        if not get_doc("stores", DEMO_STORE_ID):
            set_doc(
                "stores",
                DEMO_STORE_ID,
                {
                    "name": "VIZENT Demo Store — Gulberg, Lahore",
                    "city": "Lahore",
                    "owner_email": email,
                    "currency": "PKR",
                    "is_demo": True,
                    "created_at": utcnow().isoformat(),
                },
                merge=True,
            )
        return
    salt, pw = hash_password(s.auth_manager_password)
    set_doc(
        "users",
        uid,
        {
            "email": email,
            "name": "Store Manager",
            "role": "manager",
            "store_id": DEMO_STORE_ID,
            "password_salt": salt,
            "password_hash": pw,
            "created_at": utcnow().isoformat(),
        },
        merge=True,
    )
    set_doc(
        "stores",
        DEMO_STORE_ID,
        {
            "name": "VIZENT Demo Store — Gulberg, Lahore",
            "city": "Lahore",
            "owner_email": email,
            "currency": "PKR",
            "is_demo": True,
            "created_at": utcnow().isoformat(),
        },
        merge=True,
    )


@router.post("/signup")
def signup(body: SignupBody):
    email = _norm_email(body.email)
    if not _valid_email(email):
        raise HTTPException(400, "Enter a valid email (Gmail or any email works)")
    if len(body.password) < 8:
        raise HTTPException(400, "Password must be at least 8 characters")

    uid = f"user_{hashlib_sha(email)}"
    if get_doc("users", uid):
        raise HTTPException(409, "An account with this email already exists — sign in instead")

    store_id = f"store_{uuid.uuid4().hex[:10]}"
    salt, pw = hash_password(body.password)
    set_doc(
        "stores",
        store_id,
        {
            "name": body.store_name.strip(),
            "city": body.city.strip() or "Lahore",
            "owner_email": email,
            "owner_name": body.full_name.strip(),
            "currency": "PKR",
            "created_at": utcnow().isoformat(),
            "is_demo": False,
        },
        merge=False,
    )
    set_doc(
        "users",
        uid,
        {
            "email": email,
            "name": body.full_name.strip(),
            "role": "owner",
            "store_id": store_id,
            "password_salt": salt,
            "password_hash": pw,
            "created_at": utcnow().isoformat(),
        },
        merge=False,
    )
    return _issue_session(
        user_id=uid,
        store_id=store_id,
        email=email,
        name=body.full_name.strip(),
        role="owner",
        remember=body.remember,
        workspace="store",
    )


@router.post("/login")
def login(body: LoginBody):
    _ensure_seed_accounts()
    email = _norm_email(body.email)
    uid = f"user_{hashlib_sha(email)}"
    user = get_doc("users", uid)

    # Fallback: env bootstrap accounts if Firestore user missing
    if not user:
        s = get_settings()
        boot = {
            s.auth_manager_email.lower(): ("Store Manager", "manager", s.auth_manager_password),
            s.auth_receiver_email.lower(): ("Store Receiver", "receiver", s.auth_receiver_password),
            "owner@vizent.store": ("Owner", "owner", s.auth_manager_password),
        }
        if email in boot and body.password == boot[email][2]:
            name, role, _ = boot[email]
            salt, pw = hash_password(body.password)
            set_doc(
                "users",
                uid,
                {
                    "email": email,
                    "name": name,
                    "role": role,
                    "store_id": DEMO_STORE_ID,
                    "password_salt": salt,
                    "password_hash": pw,
                    "created_at": utcnow().isoformat(),
                },
                merge=True,
            )
            user = get_doc("users", uid)

    if not user:
        raise HTTPException(401, "Wrong email or password")
    if not verify_password(body.password, user.get("password_salt", ""), user.get("password_hash", "")):
        raise HTTPException(401, "Wrong email or password")

    store_id = user.get("store_id") or DEMO_STORE_ID
    ws = "demo" if store_id == DEMO_STORE_ID else "store"
    return _issue_session(
        user_id=uid,
        store_id=store_id,
        email=user["email"],
        name=user.get("name") or user["email"],
        role=user.get("role") or "manager",
        remember=body.remember,
        workspace=ws,
    )


@router.post("/demo")
def enter_demo(body: DemoBody | None = None):
    """One-tap demo workspace — no password. Session is labelled workspace=demo."""
    _ensure_seed_accounts()
    s = get_settings()
    email = s.auth_manager_email.lower()
    uid = f"user_{hashlib_sha(email)}"
    user = get_doc("users", uid)
    remember = bool(body.remember) if body else False
    name = (user or {}).get("name") or "Store Manager"
    return _issue_session(
        user_id=uid,
        store_id=DEMO_STORE_ID,
        email=email,
        name=name,
        role="manager",
        remember=remember,
        workspace="demo",
    )


@router.get("/me")
def me(authorization: str | None = Header(default=None)):
    user = require_user(authorization)
    set_store_context(store_id=user["store_id"], workspace=user.get("workspace"))
    return {"user": user}


@router.post("/logout")
def logout(authorization: str | None = Header(default=None)):
    token = _token(authorization)
    if token:
        from app.core.firebase import get_db

        db = get_db()
        if db is not None:
            db.collection("sessions").document(token).delete()
    return {"ok": True}


def _token(authorization: str | None) -> str | None:
    if not authorization:
        return None
    if authorization.lower().startswith("bearer "):
        return authorization.split(" ", 1)[1].strip()
    return authorization.strip()


def require_user(authorization: str | None = None) -> dict[str, Any]:
    token = _token(authorization)
    if not token:
        raise HTTPException(401, "Please sign in")
    sess = get_doc("sessions", token)
    if not sess:
        raise HTTPException(401, "Please sign in")
    if float(sess.get("exp", 0)) < time.time():
        raise HTTPException(401, "Session expired — sign in again")
    store_id = sess.get("store_id")
    if not store_id:
        raise HTTPException(401, "Session has no store — sign in again")
    workspace = sess.get("workspace") or ("demo" if store_id == DEMO_STORE_ID else "store")
    payload = _user_payload(
        user_id=str(sess.get("user_id") or ""),
        store_id=store_id,
        email=str(sess.get("email") or ""),
        name=str(sess.get("name") or sess.get("email") or ""),
        role=str(sess.get("role") or "manager"),
        workspace=workspace,
    )
    set_store_context(store_id=store_id, workspace=workspace)
    return payload
