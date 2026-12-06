#!/usr/bin/env bash
# Teste les flux OAuth2 de my-realm : Password Grant, Refresh Token,
# Client Credentials, UserInfo et rôles du JWT.
# Usage : ./scripts/test-oauth2.sh   (Keycloak doit tourner, realm importé)
set -euo pipefail

BASE_URL="${BASE_URL:-http://localhost:8080}"
REALM="${REALM:-my-realm}"
CLIENT_ID="${CLIENT_ID:-spring-app}"
CLIENT_SECRET="${CLIENT_SECRET:-dev-secret-change-me}"
TOKEN_URL="$BASE_URL/realms/$REALM/protocol/openid-connect/token"
PASS=0; FAIL=0

check() {  # check <description> <condition>
  if eval "$2"; then echo "  [OK]    $1"; PASS=$((PASS+1)); else echo "  [ECHEC] $1"; FAIL=$((FAIL+1)); fi
}
json() { python3 -c "import json,sys; d=json.load(sys.stdin); print(eval(sys.argv[1]))" "$1"; }
payload() { python3 -c "import base64,json,sys; p=sys.argv[1].split('.')[1]; print(json.dumps(json.loads(base64.urlsafe_b64decode(p+'='*(-len(p)%4)))))" "$1"; }
post() { curl -s -o /tmp/resp.json -w '%{http_code}' -X POST "$TOKEN_URL" "$@"; }

echo "1. Password Grant (user1)"
code=$(post -d grant_type=password -d client_id="$CLIENT_ID" -d client_secret="$CLIENT_SECRET" -d username=user1 -d password=user1-pass -d scope=openid)
check "statut 200" '[ "$code" = 200 ]'
ACCESS=$(json "d.get('access_token','')" < /tmp/resp.json)
REFRESH=$(json "d.get('refresh_token','')" < /tmp/resp.json)
check "access_token et refresh_token présents" '[ -n "$ACCESS" ] && [ -n "$REFRESH" ]'
check "expires_in = 300" '[ "$(json "d.get(\"expires_in\")" < /tmp/resp.json)" = 300 ]'

echo "2. Contenu de l'Access Token"
P=$(payload "$ACCESS")
check "iss = $BASE_URL/realms/$REALM" '[ "$(echo "$P" | json "d[\"iss\"]")" = "$BASE_URL/realms/$REALM" ]'
check "azp = $CLIENT_ID" '[ "$(echo "$P" | json "d[\"azp\"]")" = "$CLIENT_ID" ]'
check "user1 a le rôle admin" '[ "$(echo "$P" | json "\"admin\" in d[\"realm_access\"][\"roles\"]")" = True ]'

echo "3. Rôle de user2"
post -d grant_type=password -d client_id="$CLIENT_ID" -d client_secret="$CLIENT_SECRET" -d username=user2 -d password=user2-pass >/dev/null
P2=$(payload "$(json "d['access_token']" < /tmp/resp.json)")
check "user2 a le rôle user et pas admin" '[ "$(echo "$P2" | json "\"user\" in d[\"realm_access\"][\"roles\"] and \"admin\" not in d[\"realm_access\"][\"roles\"]")" = True ]'

echo "4. Refresh Token"
code=$(post -d grant_type=refresh_token -d client_id="$CLIENT_ID" -d client_secret="$CLIENT_SECRET" -d refresh_token="$REFRESH")
check "statut 200" '[ "$code" = 200 ]'
check "nouvel access_token différent" '[ "$(json "d.get(\"access_token\",\"\")" < /tmp/resp.json)" != "$ACCESS" ]'

echo "5. Client Credentials"
code=$(post -d grant_type=client_credentials -d client_id="$CLIENT_ID" -d client_secret="$CLIENT_SECRET")
check "statut 200" '[ "$code" = 200 ]'
check "pas de refresh_token" '[ "$(json "\"refresh_token\" in d" < /tmp/resp.json)" = False ]'

echo "6. UserInfo"
code=$(curl -s -o /tmp/resp.json -w '%{http_code}' -H "Authorization: Bearer $ACCESS" "$BASE_URL/realms/$REALM/protocol/openid-connect/userinfo")
check "statut 200 et preferred_username = user1" '[ "$code" = 200 ] && [ "$(json "d[\"preferred_username\"]" < /tmp/resp.json)" = user1 ]'

echo "7. Cas d'erreur"
code=$(post -d grant_type=password -d client_id="$CLIENT_ID" -d client_secret="$CLIENT_SECRET" -d username=user1 -d password=mauvais)
check "mauvais mot de passe refusé (401)" '[ "$code" = 401 ]'
code=$(post -d grant_type=client_credentials -d client_id="$CLIENT_ID" -d client_secret=faux)
check "mauvais client_secret refusé (401)" '[ "$code" = 401 ]'

echo
echo "Résultat : $PASS réussi(s), $FAIL échec(s)"
[ "$FAIL" -eq 0 ]
