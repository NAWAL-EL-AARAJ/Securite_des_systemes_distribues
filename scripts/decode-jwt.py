"""Décode le header et le payload d'un JWT (sans vérifier la signature).

Usage : python scripts/decode-jwt.py <TOKEN>
"""
import base64
import json
import sys


def decode_part(part: str) -> dict:
    padded = part + "=" * (-len(part) % 4)
    return json.loads(base64.urlsafe_b64decode(padded))


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("Usage : python scripts/decode-jwt.py <TOKEN>")
    parts = sys.argv[1].split(".")
    if len(parts) != 3:
        sys.exit("Jeton invalide : un JWT contient trois parties séparées par des points.")
    print("Header :")
    print(json.dumps(decode_part(parts[0]), indent=2, ensure_ascii=False))
    print("\nPayload :")
    print(json.dumps(decode_part(parts[1]), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
