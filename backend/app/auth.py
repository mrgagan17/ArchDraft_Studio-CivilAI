from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import Depends, Header, HTTPException, status
from pydantic import BaseModel, Field


DB_PATH = Path(os.environ.get("CIVILAI_DB_PATH", str(Path(__file__).resolve().parents[1] / "civilai.db")))


class SignupRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=100)
    email: str = Field(..., min_length=5, max_length=150)
    password: str = Field(..., min_length=6, max_length=128)


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=150)
    password: str = Field(..., min_length=1, max_length=128)


class UserOut(BaseModel):
    id: int
    full_name: str
    email: str
    created_at: str


class AuthResponse(BaseModel):
    token: str
    user: UserOut


def _get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                token TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS designs (
                id TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                target_sqft REAL NOT NULL,
                bhk INTEGER NOT NULL,
                facing TEXT NOT NULL,
                client_name TEXT NOT NULL,
                architect_name TEXT NOT NULL,
                step INTEGER NOT NULL,
                state_json TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            )
            """
        )
        conn.commit()


def _hash_password(password: str, salt: str) -> str:
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return dk.hex()


def _normalize_email(email: str) -> str:
    cleaned = email.strip().lower()
    if "@" not in cleaned or "." not in cleaned.split("@")[-1]:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Please enter a valid email address.")
    return cleaned


def signup_user(req: SignupRequest) -> AuthResponse:
    init_db()
    email = _normalize_email(req.email)
    full_name = req.full_name.strip()
    if len(full_name) < 2:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Full name is required.")

    salt = secrets.token_hex(16)
    pw_hash = _hash_password(req.password, salt)
    now = datetime.now(timezone.utc).isoformat()

    with _get_conn() as conn:
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists. Please log in.",
            )
        cur = conn.execute(
            "INSERT INTO users (full_name, email, password_hash, salt, created_at) VALUES (?, ?, ?, ?, ?)",
            (full_name, email, pw_hash, salt, now),
        )
        user_id = cur.lastrowid
        token = secrets.token_urlsafe(32)
        conn.execute("INSERT INTO sessions (token, user_id, created_at) VALUES (?, ?, ?)", (token, user_id, now))
        conn.commit()

    return AuthResponse(
        token=token,
        user=UserOut(id=int(user_id), full_name=full_name, email=email, created_at=now),
    )


def login_user(req: LoginRequest) -> AuthResponse:
    init_db()
    email = _normalize_email(req.email)
    with _get_conn() as conn:
        row = conn.execute(
            "SELECT id, full_name, email, password_hash, salt, created_at FROM users WHERE email = ?",
            (email,),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")
        cand_hash = _hash_password(req.password, row["salt"])
        if not hmac.compare_digest(cand_hash, row["password_hash"]):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")

        token = secrets.token_urlsafe(32)
        now = datetime.now(timezone.utc).isoformat()
        conn.execute("INSERT INTO sessions (token, user_id, created_at) VALUES (?, ?, ?)", (token, row["id"], now))
        conn.commit()

        user = UserOut(
            id=int(row["id"]),
            full_name=row["full_name"],
            email=row["email"],
            created_at=row["created_at"],
        )
    return AuthResponse(token=token, user=user)


def logout_token(token: str) -> None:
    init_db()
    with _get_conn() as conn:
        conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
        conn.commit()


def get_current_user(authorization: Optional[str] = Header(default=None)) -> UserOut:
    init_db()
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please log in to access the design studio.",
        )
    token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing session token.")

    with _get_conn() as conn:
        row = conn.execute(
            """
            SELECT u.id, u.full_name, u.email, u.created_at
            FROM sessions s
            JOIN users u ON u.id = s.user_id
            WHERE s.token = ?
            """,
            (token,),
        ).fetchone()
    if not row:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or invalid. Please log in again.",
        )
    return UserOut(
        id=int(row["id"]),
        full_name=row["full_name"],
        email=row["email"],
        created_at=row["created_at"],
    )


class SavedDesignSummary(BaseModel):
    id: str
    title: str
    target_sqft: float
    bhk: int
    facing: str
    client_name: str
    architect_name: str
    step: int
    updated_at: str


class SaveDesignRequest(BaseModel):
    id: Optional[str] = None
    title: str
    target_sqft: float
    bhk: int
    facing: str
    client_name: str
    architect_name: str
    step: int
    state: Dict[str, Any]


def save_user_design(user_id: int, req: SaveDesignRequest) -> SavedDesignSummary:
    init_db()
    design_id = req.id or secrets.token_urlsafe(12)
    now = datetime.now(timezone.utc).isoformat()
    state_str = json.dumps(req.state)

    with _get_conn() as conn:
        existing = conn.execute("SELECT user_id FROM designs WHERE id = ?", (design_id,)).fetchone()
        if existing and int(existing["user_id"]) != user_id:
            design_id = secrets.token_urlsafe(12)
            existing = None

        if existing:
            conn.execute(
                """
                UPDATE designs
                SET title=?, target_sqft=?, bhk=?, facing=?, client_name=?, architect_name=?, step=?, state_json=?, updated_at=?
                WHERE id=? AND user_id=?
                """,
                (
                    req.title,
                    req.target_sqft,
                    req.bhk,
                    req.facing,
                    req.client_name,
                    req.architect_name,
                    req.step,
                    state_str,
                    now,
                    design_id,
                    user_id,
                ),
            )
        else:
            conn.execute(
                """
                INSERT INTO designs (id, user_id, title, target_sqft, bhk, facing, client_name, architect_name, step, state_json, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    design_id,
                    user_id,
                    req.title,
                    req.target_sqft,
                    req.bhk,
                    req.facing,
                    req.client_name,
                    req.architect_name,
                    req.step,
                    state_str,
                    now,
                ),
            )
        conn.commit()

    return SavedDesignSummary(
        id=design_id,
        title=req.title,
        target_sqft=req.target_sqft,
        bhk=req.bhk,
        facing=req.facing,
        client_name=req.client_name,
        architect_name=req.architect_name,
        step=req.step,
        updated_at=now,
    )


def list_user_designs(user_id: int) -> List[SavedDesignSummary]:
    init_db()
    with _get_conn() as conn:
        rows = conn.execute(
            """
            SELECT id, title, target_sqft, bhk, facing, client_name, architect_name, step, updated_at
            FROM designs
            WHERE user_id = ?
            ORDER BY updated_at DESC
            LIMIT 30
            """,
            (user_id,),
        ).fetchall()
    return [
        SavedDesignSummary(
            id=str(r["id"]),
            title=str(r["title"]),
            target_sqft=float(r["target_sqft"]),
            bhk=int(r["bhk"]),
            facing=str(r["facing"]),
            client_name=str(r["client_name"]),
            architect_name=str(r["architect_name"]),
            step=int(r["step"]),
            updated_at=str(r["updated_at"]),
        )
        for r in rows
    ]


def get_user_design(user_id: int, design_id: str) -> Dict[str, Any]:
    init_db()
    with _get_conn() as conn:
        row = conn.execute(
            "SELECT id, title, step, updated_at, state_json FROM designs WHERE id = ? AND user_id = ?",
            (design_id, user_id),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Saved design not found.")
    return {
        "id": str(row["id"]),
        "title": str(row["title"]),
        "step": int(row["step"]),
        "updated_at": str(row["updated_at"]),
        "state": json.loads(row["state_json"]),
    }


def delete_user_design(user_id: int, design_id: str) -> None:
    init_db()
    with _get_conn() as conn:
        conn.execute("DELETE FROM designs WHERE id = ? AND user_id = ?", (design_id, user_id))
        conn.commit()

