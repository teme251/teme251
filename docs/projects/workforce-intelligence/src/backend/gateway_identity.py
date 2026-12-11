"""Consume the identity already authenticated by the trusted identity gateway."""
from __future__ import annotations

import base64
import json
from dataclasses import dataclass

from flask import Request


class IdentityError(ValueError):
    """Raised when a supplied gateway identity signal is malformed."""


@dataclass(frozen=True)
class GatewayIdentity:
    email: str
    name: str
    entra_roles: tuple[str, ...]
    app_roles: tuple[str, ...]
    source: str


def _decode_segment(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)


def _jwt_claims(token: str) -> dict:
    parts = token.split(".")
    if len(parts) != 3:
        raise IdentityError("Gateway JWT cookie is malformed.")
    try:
        claims = json.loads(_decode_segment(parts[1]).decode("utf-8"))
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise IdentityError("Gateway JWT payload is malformed.") from exc
    if not isinstance(claims, dict):
        raise IdentityError("Gateway JWT payload must be a JSON object.")
    return claims


def _decode_header_roles(raw: str) -> tuple[str, ...]:
    if not raw.strip():
        return ()
    try:
        encoded_roles = json.loads(raw)
        if not isinstance(encoded_roles, list):
            raise TypeError
        roles = []
        for encoded in encoded_roles:
            if not isinstance(encoded, str):
                raise TypeError
            roles.append(_decode_segment(encoded).decode("utf-8"))
        return tuple(role for role in roles if role.strip())
    except (TypeError, ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise IdentityError(
            "Gateway roles header must be a JSON array of base64-encoded role names."
        ) from exc


def _map_roles(entra_roles: tuple[str, ...], role_map: dict[str, str]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(role_map[role] for role in entra_roles if role in role_map))


def extract_gateway_identity(request: Request, settings) -> GatewayIdentity | None:
    """Return gateway identity from JWT cookie, headers, or debug-only shortcut."""
    token = request.cookies.get(settings.GATEWAY_JWT_COOKIE, "").strip()
    if token:
        claims = _jwt_claims(token)
        email = str(
            claims.get("email")
            or claims.get("preferred_username")
            or claims.get("upn")
            or ""
        ).strip()
        if not email:
            raise IdentityError("Gateway JWT does not contain an email identity claim.")
        name = str(claims.get("name") or email).strip()
        raw_roles = claims.get("roles", [])
        if not isinstance(raw_roles, list) or not all(
            isinstance(role, str) for role in raw_roles
        ):
            raise IdentityError("Gateway JWT roles claim must be an array of strings.")
        entra_roles = tuple(role for role in raw_roles if role.strip())
        return GatewayIdentity(
            email=email,
            name=name,
            entra_roles=entra_roles,
            app_roles=_map_roles(entra_roles, settings.ENTRA_ROLE_MAP),
            source="jwt_cookie",
        )

    email = request.headers.get(settings.GATEWAY_EMAIL_HEADER, "").strip()
    if email:
        name = request.headers.get(settings.GATEWAY_NAME_HEADER, email).strip() or email
        entra_roles = _decode_header_roles(
            request.headers.get(settings.GATEWAY_ROLES_HEADER, "")
        )
        return GatewayIdentity(
            email=email,
            name=name,
            entra_roles=entra_roles,
            app_roles=_map_roles(entra_roles, settings.ENTRA_ROLE_MAP),
            source="gateway_headers",
        )

    if settings.DEBUG and settings.DEV_USER_EMAIL:
        return GatewayIdentity(
            email=settings.DEV_USER_EMAIL,
            name=settings.DEV_USER_EMAIL,
            entra_roles=(),
            app_roles=("development-admin",),
            source="debug_shortcut",
        )
    return None
