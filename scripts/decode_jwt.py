"""Décode le header et le payload d'un JWT (sans vérifier la signature).

Affiche aussi un résumé : utilisateur, client, rôles du realm et expiration.

Usage : python scripts/decode_jwt.py <TOKEN>
"""
import base64
import binascii
import json
import sys
from datetime import datetime, timezone


class InvalidTokenError(ValueError):
    """Le jeton n'est pas un JWT lisible."""


def decode_part(part: str) -> dict:
    """Décode une partie base64url d'un JWT en dictionnaire."""
    padded = part + "=" * (-len(part) % 4)
    try:
        data = json.loads(base64.urlsafe_b64decode(padded))
    except (binascii.Error, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise InvalidTokenError(f"Partie illisible : {exc}") from exc
    if not isinstance(data, dict):
        raise InvalidTokenError("Une partie du jeton n'est pas un objet JSON.")
    return data


def decode(token: str) -> tuple[dict, dict]:
    """Renvoie (header, payload) d'un JWT."""
    parts = token.strip().split(".")
    if len(parts) != 3:
        raise InvalidTokenError("Un JWT contient trois parties séparées par des points.")
    return decode_part(parts[0]), decode_part(parts[1])


def realm_roles(payload: dict) -> list[str]:
    """Rôles du realm (claim realm_access.roles de Keycloak)."""
    return list(payload.get("realm_access", {}).get("roles", []))


def is_expired(payload: dict, now: datetime | None = None) -> bool:
    """Vrai si le claim exp est dépassé. Un jeton sans exp n'expire pas."""
    if "exp" not in payload:
        return False
    now = now or datetime.now(timezone.utc)
    return now.timestamp() >= payload["exp"]


def summary(payload: dict, now: datetime | None = None) -> list[str]:
    """Lignes de résumé lisibles du payload."""
    lines = [
        f"Type        : {payload.get('typ', '?')}",
        f"Émetteur    : {payload.get('iss', '?')}",
        f"Client      : {payload.get('azp', '?')}",
        f"Utilisateur : {payload.get('preferred_username', payload.get('sub', '?'))}",
        f"Rôles realm : {', '.join(realm_roles(payload)) or 'aucun'}",
    ]
    if "exp" in payload:
        exp = datetime.fromtimestamp(payload["exp"], timezone.utc)
        state = "expiré" if is_expired(payload, now) else "valide"
        lines.append(f"Expiration  : {exp:%Y-%m-%d %H:%M:%S} UTC ({state})")
    return lines


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("Usage : python scripts/decode_jwt.py <TOKEN>", file=sys.stderr)
        return 2
    try:
        header, payload = decode(argv[1])
    except InvalidTokenError as exc:
        print(f"Jeton invalide : {exc}", file=sys.stderr)
        return 1
    print("Header :")
    print(json.dumps(header, indent=2, ensure_ascii=False))
    print("\nPayload :")
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    print("\nRésumé :")
    print("\n".join(summary(payload)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
