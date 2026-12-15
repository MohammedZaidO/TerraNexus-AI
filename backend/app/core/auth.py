from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import base64
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
from typing import Literal
from fastapi import Depends, Header, HTTPException, Request, Response, WebSocket

from app.core.config import settings

SESSION_COOKIE_NAME = "terranexus_session"
UserRole = Literal["viewer", "operator"]


@dataclass
class AuthUser:
    username: str
    role: UserRole


class AuthManager:
    """
    Lightweight, production-oriented local authentication manager:
    - Separate operator, read-only viewer, and physical robot device credentials.
    - HMAC-SHA256 signed session tokens (HttpOnly cookie or Authorization: Bearer).
    - Short-lived single-use 6-digit robot pairing codes.
    - If env vars are unset on first local lab boot, generates ephemeral/bootstrap
      credentials into a 0600 gitignored local file (never hardcoded in source).
    """

    def __init__(self) -> None:
        self._bootstrap_path = Path(".terranexus-lab-secrets.env")
        self._secret_key: str = ""
        self._operator_password: str = ""
        self._viewer_password: str = ""
        self._robot_device_token: str = ""
        self._pairing_codes: dict[str, tuple[datetime, str]] = {}
        self.reload_from_env()

    def reload_from_env(self) -> None:
        env_secret = os.environ.get("AUTH_SECRET_KEY") or settings.auth_secret_key
        env_op = os.environ.get("OPERATOR_PASSWORD") or settings.operator_password
        env_vw = os.environ.get("VIEWER_PASSWORD") or settings.viewer_password
        env_dev = os.environ.get("ROBOT_DEVICE_TOKEN") or settings.robot_device_token

        bootstrap_vals: dict[str, str] = {}
        if self._bootstrap_path.exists():
            for line in self._bootstrap_path.read_text(encoding="utf-8").splitlines():
                if "=" in line and not line.strip().startswith("#"):
                    k, v = line.split("=", 1)
                    bootstrap_vals[k.strip()] = v.strip()

        generated = False
        if not env_secret:
            env_secret = bootstrap_vals.get("AUTH_SECRET_KEY") or secrets.token_urlsafe(32)
            generated = generated or ("AUTH_SECRET_KEY" not in bootstrap_vals)
        if not env_op:
            env_op = bootstrap_vals.get("OPERATOR_PASSWORD") or f"tnx-op-{secrets.token_hex(4)}"
            generated = generated or ("OPERATOR_PASSWORD" not in bootstrap_vals)
        if not env_vw:
            env_vw = bootstrap_vals.get("VIEWER_PASSWORD") or f"tnx-vw-{secrets.token_hex(4)}"
            generated = generated or ("VIEWER_PASSWORD" not in bootstrap_vals)
        if not env_dev:
            env_dev = bootstrap_vals.get("ROBOT_DEVICE_TOKEN") or f"tnx-dev-{secrets.token_urlsafe(18)}"
            generated = generated or ("ROBOT_DEVICE_TOKEN" not in bootstrap_vals)

        self._secret_key = env_secret
        self._operator_password = env_op
        self._viewer_password = env_vw
        self._robot_device_token = env_dev

        if generated:
            try:
                lines = [
                    "# Auto-generated local laboratory credentials (gitignored, chmod 600)\n",
                    f"OPERATOR_USERNAME={settings.operator_username}\n",
                    f"VIEWER_USERNAME={settings.viewer_username}\n",
                ]
                if not (os.environ.get("AUTH_SECRET_KEY") or settings.auth_secret_key):
                    lines.append(f"AUTH_SECRET_KEY={self._secret_key}\n")
                if not (os.environ.get("OPERATOR_PASSWORD") or settings.operator_password):
                    lines.append(f"OPERATOR_PASSWORD={self._operator_password}\n")
                if not (os.environ.get("VIEWER_PASSWORD") or settings.viewer_password):
                    lines.append(f"VIEWER_PASSWORD={self._viewer_password}\n")
                if not (os.environ.get("ROBOT_DEVICE_TOKEN") or settings.robot_device_token):
                    lines.append(f"ROBOT_DEVICE_TOKEN={self._robot_device_token}\n")
                fd = os.open(
                    self._bootstrap_path,
                    os.O_WRONLY | os.O_CREAT | os.O_TRUNC,
                    0o600,
                )
                with os.fdopen(fd, "w", encoding="utf-8") as fh:
                    fh.writelines(lines)
                os.chmod(self._bootstrap_path, 0o600)
            except OSError:
                pass

    def verify_user_credentials(self, username: str, password: str) -> AuthUser | None:
        op_user = os.environ.get("OPERATOR_USERNAME") or settings.operator_username
        vw_user = os.environ.get("VIEWER_USERNAME") or settings.viewer_username
        if hmac.compare_digest(username, op_user) and hmac.compare_digest(password, self._operator_password):
            return AuthUser(username=op_user, role="operator")
        if hmac.compare_digest(username, vw_user) and hmac.compare_digest(password, self._viewer_password):
            return AuthUser(username=vw_user, role="viewer")
        return None

    def verify_device_token(self, token: str | None) -> bool:
        if not token or not self._robot_device_token:
            return False
        return hmac.compare_digest(token, self._robot_device_token)

    def issue_session_token(self, user: AuthUser) -> str:
        now = datetime.now(timezone.utc)
        exp = now + timedelta(hours=settings.auth_token_ttl_hours)
        payload = {
            "sub": user.username,
            "role": user.role,
            "iat": int(now.timestamp()),
            "exp": int(exp.timestamp()),
            "jti": secrets.token_hex(8),
        }
        payload_b64 = base64.urlsafe_b64encode(
            json.dumps(payload, separators=(",", ":")).encode("utf-8")
        ).decode("ascii").rstrip("=")
        sig = hmac.new(
            self._secret_key.encode("utf-8"),
            payload_b64.encode("ascii"),
            hashlib.sha256,
        ).digest()
        sig_b64 = base64.urlsafe_b64encode(sig).decode("ascii").rstrip("=")
        return f"{payload_b64}.{sig_b64}"

    def decode_session_token(self, token: str | None) -> AuthUser | None:
        if not token or "." not in token:
            return None
        try:
            payload_b64, sig_b64 = token.split(".", 1)
            expected_sig = hmac.new(
                self._secret_key.encode("utf-8"),
                payload_b64.encode("ascii"),
                hashlib.sha256,
            ).digest()
            expected_b64 = base64.urlsafe_b64encode(expected_sig).decode("ascii").rstrip("=")
            if not hmac.compare_digest(sig_b64, expected_b64):
                return None
            padded = payload_b64 + "=" * (-len(payload_b64) % 4)
            payload = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
            if int(payload.get("exp", 0)) < int(datetime.now(timezone.utc).timestamp()):
                return None
            role = payload.get("role")
            sub = payload.get("sub")
            if role not in ("viewer", "operator") or not isinstance(sub, str):
                return None
            return AuthUser(username=sub, role=role)
        except Exception:
            return None

    def create_pairing_code(self, robot_id: str) -> dict[str, str]:
        now = datetime.now(timezone.utc)
        # Prune expired codes
        self._pairing_codes = {
            c: (exp, rid) for c, (exp, rid) in self._pairing_codes.items() if exp > now
        }
        code = f"{secrets.randbelow(900000) + 100000}"
        expires_at = now + timedelta(minutes=5)
        self._pairing_codes[code] = (expires_at, robot_id)
        return {
            "pairing_code": code,
            "robot_id": robot_id,
            "expires_at": expires_at.isoformat(),
        }

    def consume_pairing_code(self, code: str, robot_id: str) -> bool:
        now = datetime.now(timezone.utc)
        entry = self._pairing_codes.get(code)
        if not entry:
            return False
        exp, expected_rid = entry
        if exp < now or expected_rid != robot_id:
            return False
        del self._pairing_codes[code]
        return True


auth_manager = AuthManager()


def _extract_token_from_request(request: Request) -> str | None:
    auth_hdr = request.headers.get("authorization")
    if auth_hdr and auth_hdr.lower().startswith("bearer "):
        return auth_hdr[7:].strip()
    return request.cookies.get(SESSION_COOKIE_NAME)


def get_optional_user(request: Request) -> AuthUser | None:
    return auth_manager.decode_session_token(_extract_token_from_request(request))


def require_authenticated_user(request: Request) -> AuthUser:
    user = get_optional_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required. Sign in as viewer or operator.")
    return user


def require_operator(user: AuthUser = Depends(require_authenticated_user)) -> AuthUser:
    if user.role != "operator":
        raise HTTPException(
            status_code=403,
            detail="Operator role required for physical controls, approvals, and configuration changes.",
        )
    return user


def require_robot_device(
    x_terrascout_device_token: str | None = Header(default=None, alias="X-TerraScout-Device-Token"),
) -> str:
    if not auth_manager.verify_device_token(x_terrascout_device_token):
        raise HTTPException(
            status_code=401,
            detail="Valid X-TerraScout-Device-Token header required for robot device endpoints.",
        )
    return "terrascout-device"


def authenticate_websocket(websocket: WebSocket) -> AuthUser | None:
    # Authenticate via HttpOnly cookie or Authorization header — never URL query params
    auth_hdr = websocket.headers.get("authorization")
    token: str | None = None
    if auth_hdr and auth_hdr.lower().startswith("bearer "):
        token = auth_hdr[7:].strip()
    if not token:
        token = websocket.cookies.get(SESSION_COOKIE_NAME)
    return auth_manager.decode_session_token(token)


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=False,  # Local LAN HTTP; reverse proxy HTTPS adds Secure in production
        max_age=settings.auth_token_ttl_hours * 3600,
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
