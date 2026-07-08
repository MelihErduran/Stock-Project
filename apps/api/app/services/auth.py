import re
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.config import settings

SESSION_COOKIE = "session"
SESSION_DAYS = 7
SYMBOL_PATTERN = re.compile(r"^[A-Z][A-Z0-9.\-]{0,15}$")

SYMBOL_COMPANY_NAMES: dict[str, str] = {
    "NVDA": "NVIDIA Corp",
    "AAPL": "Apple Inc",
    "TSLA": "Tesla Inc",
    "MSFT": "Microsoft Corp",
    "AMZN": "Amazon.com Inc",
    "SPY": "SPDR S&P 500 ETF",
    "GOOGL": "Alphabet Inc",
    "META": "Meta Platforms Inc",
    "AMD": "Advanced Micro Devices",
    "QQQ": "Invesco QQQ Trust",
}


def normalize_symbol(symbol: str) -> str:
    return symbol.strip().upper()


def validate_symbol(symbol: str) -> str:
    normalized = normalize_symbol(symbol)
    if not normalized or not SYMBOL_PATTERN.match(normalized):
        raise ValueError("Invalid ticker symbol")
    return normalized


def company_name_for_symbol(symbol: str) -> str:
    return SYMBOL_COMPANY_NAMES.get(symbol, symbol)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode(), password_hash.encode())


def create_session_token(*, user_id: str, email: str, role: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "email": email,
        "role": role,
        "iat": now,
        "exp": now + timedelta(days=SESSION_DAYS),
    }
    return jwt.encode(payload, settings.session_secret, algorithm="HS256")


def decode_session_token(token: str) -> dict:
    return jwt.decode(token, settings.session_secret, algorithms=["HS256"])


def is_admin_email(email: str) -> bool:
    normalized = email.strip().lower()
    return normalized in settings.admin_email_set
