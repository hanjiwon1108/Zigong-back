import os
import sqlite3
import secrets
import hashlib
from datetime import datetime, timedelta
from typing import Optional, Iterable

from models.domain import User, Transaction

DB_DIR = os.getenv("DB_DIR", os.path.join(os.path.dirname(__file__), ""))
DB_PATH = os.getenv("DB_PATH", os.path.join(DB_DIR, "app.db"))
PBKDF2_ITERATIONS = 120_000


def _ensure_db_dir() -> None:
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)


def get_connection() -> sqlite3.Connection:
    _ensure_db_dir()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                password_salt TEXT NOT NULL,
                monthly_income INTEGER NOT NULL,
                total_assets INTEGER NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                date TEXT NOT NULL,
                time TEXT NOT NULL,
                category TEXT NOT NULL,
                amount INTEGER NOT NULL,
                description TEXT NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                token TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                expires_at TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS user_financial_products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                product_type TEXT NOT NULL,
                fin_prdt_nm TEXT NOT NULL,
                kor_co_nm TEXT NOT NULL,
                monthly_amount INTEGER NOT NULL,
                intr_rate REAL NOT NULL,
                save_trm INTEGER NOT NULL,
                start_date TEXT NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
            """
        )
        conn.commit()


def _hash_password(password: str, salt: str) -> str:
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        PBKDF2_ITERATIONS,
    )
    return digest.hex()


def create_user(
    name: str,
    email: str,
    password: str,
    monthly_income: int,
    total_assets: int,
) -> User:
    email = email.strip().lower()
    salt = secrets.token_hex(16)
    password_hash = _hash_password(password, salt)
    created_at = datetime.utcnow().isoformat()
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO users (name, email, password_hash, password_salt, monthly_income, total_assets, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (name, email, password_hash, salt, monthly_income, total_assets, created_at),
        )
        user_id = cursor.lastrowid
        conn.commit()
    if user_id is None:
        raise RuntimeError("사용자 ID 생성에 실패했습니다.")
    return User(id=user_id, name=name, email=email, monthly_income=monthly_income, total_assets=total_assets)


def get_user_by_email(email: str) -> Optional[sqlite3.Row]:
    normalized_email = email.strip().lower()
    with get_connection() as conn:
        return conn.execute(
            "SELECT * FROM users WHERE email = ?",
            (normalized_email,),
        ).fetchone()


def get_user_by_id(user_id: int) -> Optional[User]:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if not row:
        return None
    return User(
        id=row["id"],
        name=row["name"],
        email=row["email"],
        monthly_income=row["monthly_income"],
        total_assets=row["total_assets"],
    )


def update_user(
    user_id: int,
    name: str,
    email: str,
    monthly_income: int,
    total_assets: int,
) -> User:
    normalized_email = email.strip().lower()
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE users
            SET name = ?, email = ?, monthly_income = ?, total_assets = ?
            WHERE id = ?
            """,
            (name, normalized_email, monthly_income, total_assets, user_id),
        )
        conn.commit()
    updated = get_user_by_id(user_id)
    if not updated:
        raise RuntimeError("사용자를 찾을 수 없습니다.")
    return updated


def verify_user(email: str, password: str) -> Optional[User]:
    row = get_user_by_email(email)
    if not row:
        return None
    expected_hash = _hash_password(password, row["password_salt"])
    if expected_hash != row["password_hash"]:
        return None
    return User(
        id=row["id"],
        name=row["name"],
        email=row["email"],
        monthly_income=row["monthly_income"],
        total_assets=row["total_assets"],
    )


def create_session(user_id: int, ttl_hours: int = 12) -> str:
    token = secrets.token_urlsafe(32)
    now = datetime.utcnow()
    expires_at = (now + timedelta(hours=ttl_hours)).isoformat()
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO sessions (token, user_id, expires_at, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (token, user_id, expires_at, now.isoformat()),
        )
        conn.commit()
    return token


def insert_transactions(transactions: Iterable[Transaction]) -> None:
    payload = [
        (t.user_id, t.date, t.time, t.category, t.amount, t.description)
        for t in transactions
    ]
    if not payload:
        return
    with get_connection() as conn:
        conn.executemany(
            """
            INSERT INTO transactions (user_id, date, time, category, amount, description)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            payload,
        )
        conn.commit()


def get_transactions_for_user(user_id: int) -> list[Transaction]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, user_id, date, time, category, amount, description
            FROM transactions
            WHERE user_id = ?
            ORDER BY date DESC, time DESC
            """,
            (user_id,),
        ).fetchall()
    return [
        Transaction(
            id=row["id"],
            user_id=row["user_id"],
            date=row["date"],
            time=row["time"],
            category=row["category"],
            amount=row["amount"],
            description=row["description"],
        )
        for row in rows
    ]


def get_transaction_count(user_id: int) -> int:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT COUNT(1) as cnt FROM transactions WHERE user_id = ?",
            (user_id,),
        ).fetchone()
    return int(row["cnt"]) if row else 0


def get_financial_products(user_id: int):
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM user_financial_products WHERE user_id = ? ORDER BY id DESC",
            (user_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def add_financial_product(user_id: int, product_type: str, fin_prdt_nm: str, kor_co_nm: str,
                           monthly_amount: int, intr_rate: float, save_trm: int, start_date: str) -> int:
    with get_connection() as conn:
        cursor = conn.execute(
            """INSERT INTO user_financial_products
               (user_id, product_type, fin_prdt_nm, kor_co_nm, monthly_amount, intr_rate, save_trm, start_date)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (user_id, product_type, fin_prdt_nm, kor_co_nm, monthly_amount, intr_rate, save_trm, start_date),
        )
        conn.commit()
    return cursor.lastrowid


def delete_financial_product(product_id: int, user_id: int) -> bool:
    with get_connection() as conn:
        cursor = conn.execute(
            "DELETE FROM user_financial_products WHERE id = ? AND user_id = ?",
            (product_id, user_id),
        )
        conn.commit()
    return cursor.rowcount > 0
