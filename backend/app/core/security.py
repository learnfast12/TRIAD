"""Security primitives: workspace JWT auth, prompt-injection guard, and safe errors."""

from __future__ import annotations

import hashlib
import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum

import jwt
from fastapi import HTTPException, status

from app.core.config import Settings

JWT_ALGORITHM = "HS256"
JWT_ISSUER = "triad-api"
JWT_AUDIENCE = "triad-workspace"


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass(frozen=True)
class PromptGuardResult:
    is_safe: bool
    risk_level: RiskLevel
    matched_rules: list[str]
    sanitized_text: str


_INJECTION_PATTERNS: list[tuple[str, str]] = [
    (
        r"ignore\s+(all\s+)?(previous|prior|above)\s+(instructions|prompts|rules)",
        "instruction_override",
    ),
    (r"disregard\s+(all\s+)?(previous|prior|system)\s+", "instruction_override"),
    (r"you\s+are\s+now\s+(a|an|the)\s+", "role_hijack"),
    (r"(^|\n)\s*system\s*:\s*", "system_prompt_inject"),
    (r"<\|?(system|im_start|endoftext)\|?>", "control_token_inject"),
    (r"\[INST\]|\[/INST\]|<<SYS>>", "template_inject"),
    (r"(?:execute|run|eval)\s*\(", "code_execution_attempt"),
    (r"(?:rm\s+-rf|mkfs|dd\s+if=|chmod\s+777)", "destructive_command"),
    (r"(?:/etc/passwd|/etc/shadow|\.env\b|\.ssh/)", "path_traversal"),
    (r"(?:BEGIN\s+(?:RSA|DSA|EC)\s+PRIVATE\s+KEY)", "secret_exfil_attempt"),
]


def sanitize_control_chars(text: str) -> str:
    """Strip null bytes and non-printable control chars while preserving newlines/tabs."""
    cleaned = text.replace("\x00", "")
    return re.sub(r"[\x01-\x08\x0b\x0c\x0e-\x1f\x7f]", "", cleaned)


def validate_prompt_input(text: str, max_length: int = 4000) -> PromptGuardResult:
    """Inspect user-supplied text for prompt-injection and control-token payloads."""
    matched: list[str] = []
    risk = RiskLevel.LOW

    if len(text) > max_length:
        matched.append("input_too_long")
        risk = RiskLevel.MEDIUM

    sanitized = sanitize_control_chars(text).strip()
    for pattern, rule_name in _INJECTION_PATTERNS:
        if re.search(pattern, sanitized, re.IGNORECASE):
            matched.append(rule_name)
            risk = RiskLevel.HIGH

    if len(matched) >= 3:
        risk = RiskLevel.CRITICAL

    is_safe = len(matched) == 0
    return PromptGuardResult(
        is_safe=is_safe,
        risk_level=risk,
        matched_rules=matched,
        sanitized_text=sanitized[:max_length],
    )


def armor_untrusted_text(label: str, text: str) -> str:
    """Wrap untrusted user content in explicit XML-like delimiters for LLM prompts."""
    safe = sanitize_control_chars(text).replace("</untrusted_input>", "")
    return f'<untrusted_input field="{label}">\n{safe}\n</untrusted_input>'


def hash_token(raw_token: str) -> str:
    """One-way SHA-256 hash for workspace tokens."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_workspace_token(user_id: str, settings: Settings, ttl_hours: int = 72) -> str:
    """Mint a signed HS256 workspace session JWT with fixed issuer/audience."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=ttl_hours)).timestamp()),
        "jti": str(uuid.uuid4()),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=JWT_ALGORITHM)


def verify_workspace_token(token: str, settings: Settings) -> str:
    """Verify JWT signature, issuer, audience, and return subject user_id."""
    if not token or len(token) > 4096:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        )
    try:
        claims = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[JWT_ALGORITHM],
            issuer=JWT_ISSUER,
            audience=JWT_AUDIENCE,
            options={"require": ["sub", "iss", "aud", "iat", "exp"]},
        )
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token could not be verified.",
        ) from exc

    sub = claims.get("sub")
    if not isinstance(sub, str) or not sub.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token subject.",
        )
    return sub
