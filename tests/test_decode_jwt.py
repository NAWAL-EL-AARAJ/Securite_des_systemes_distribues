"""Tests unitaires de scripts/decode_jwt.py.

Lancer : python -m unittest discover -s tests -v
"""
import base64
import json
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import decode_jwt  # noqa: E402


def b64url(data: dict) -> str:
    raw = json.dumps(data).encode()
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def make_token(payload: dict, header: dict | None = None) -> str:
    header = header or {"alg": "RS256", "typ": "JWT"}
    return f"{b64url(header)}.{b64url(payload)}.signature"


PAYLOAD = {
    "exp": 1_800_000_000,
    "iss": "http://localhost:8080/realms/my-realm",
    "azp": "spring-app",
    "typ": "Bearer",
    "preferred_username": "user1",
    "realm_access": {"roles": ["offline_access", "admin"]},
}


class DecodeTest(unittest.TestCase):
    def test_decode_header_et_payload(self):
        header, payload = decode_jwt.decode(make_token(PAYLOAD))
        self.assertEqual(header["alg"], "RS256")
        self.assertEqual(payload["azp"], "spring-app")

    def test_padding_base64_absent(self):
        # Les JWT n'ont pas de "=" final : chaque longueur doit être acceptée.
        for name in ["a", "ab", "abc", "abcd"]:
            _, payload = decode_jwt.decode(make_token({"sub": name}))
            self.assertEqual(payload["sub"], name)

    def test_caracteres_base64url(self):
        # "?>" et "~~" donnent "-" et "_" en base64url.
        _, payload = decode_jwt.decode(make_token({"x": "?>?>~~~"}))
        self.assertEqual(payload["x"], "?>?>~~~")

    def test_espaces_autour_du_jeton(self):
        _, payload = decode_jwt.decode("  " + make_token(PAYLOAD) + "\n")
        self.assertEqual(payload["iss"], PAYLOAD["iss"])

    def test_nombre_de_parties_incorrect(self):
        for token in ["abc", "a.b", "a.b.c.d", ""]:
            with self.assertRaises(decode_jwt.InvalidTokenError):
                decode_jwt.decode(token)

    def test_partie_illisible(self):
        with self.assertRaises(decode_jwt.InvalidTokenError):
            decode_jwt.decode("!!!.???.sig")

    def test_partie_qui_nest_pas_un_objet(self):
        liste = base64.urlsafe_b64encode(b"[1, 2]").rstrip(b"=").decode()
        with self.assertRaises(decode_jwt.InvalidTokenError):
            decode_jwt.decode(f"{liste}.{liste}.sig")


class RolesEtExpirationTest(unittest.TestCase):
    def test_roles_du_realm(self):
        self.assertEqual(decode_jwt.realm_roles(PAYLOAD), ["offline_access", "admin"])

    def test_sans_roles(self):
        self.assertEqual(decode_jwt.realm_roles({}), [])

    def test_expiration(self):
        avant = datetime.fromtimestamp(PAYLOAD["exp"] - 1, timezone.utc)
        apres = datetime.fromtimestamp(PAYLOAD["exp"], timezone.utc)
        self.assertFalse(decode_jwt.is_expired(PAYLOAD, avant))
        self.assertTrue(decode_jwt.is_expired(PAYLOAD, apres))

    def test_sans_exp_nexpire_pas(self):
        self.assertFalse(decode_jwt.is_expired({}))

    def test_resume(self):
        avant = datetime.fromtimestamp(PAYLOAD["exp"] - 60, timezone.utc)
        texte = "\n".join(decode_jwt.summary(PAYLOAD, avant))
        self.assertIn("user1", texte)
        self.assertIn("admin", texte)
        self.assertIn("(valide)", texte)


class MainTest(unittest.TestCase):
    def test_codes_de_retour(self):
        self.assertEqual(decode_jwt.main(["decode_jwt.py"]), 2)
        self.assertEqual(decode_jwt.main(["decode_jwt.py", "pas-un-jwt"]), 1)


if __name__ == "__main__":
    unittest.main()
