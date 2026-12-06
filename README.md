# Keycloak Config

[![CI](https://github.com/NAWAL-EL-AARAJ/Securite_des_systemes_distribues/actions/workflows/ci.yml/badge.svg)](https://github.com/NAWAL-EL-AARAJ/Securite_des_systemes_distribues/actions/workflows/ci.yml)

Mise en place de **Keycloak** pour sécuriser une application (`spring-app`) : création d'un realm, d'un client, d'utilisateurs et de rôles, puis validation de l'authentification avec **Postman** (Password Grant, Refresh Token, Client Credentials) et analyse des **JWT**.

**Auteur :** NAWAL EL-AARAJ

---

## Table des matières

1. [Présentation](#1-présentation)
2. [Prérequis](#2-prérequis)
3. [Démarrer Keycloak](#3-démarrer-keycloak)
4. [Créer un compte Admin](#4-créer-un-compte-admin)
5. [Créer un Realm](#5-créer-un-realm)
6. [Créer un client à sécuriser](#6-créer-un-client-à-sécuriser)
7. [Créer des utilisateurs](#7-créer-des-utilisateurs)
8. [Créer des rôles](#8-créer-des-rôles)
9. [Affecter les rôles aux utilisateurs](#9-affecter-les-rôles-aux-utilisateurs)
10. [Tests avec Postman](#10-tests-avec-postman)
    - [10.1 Authentification avec mot de passe](#101-authentification-avec-mot-de-passe-password-grant)
    - [10.2 Analyse des JWT](#102-analyse-des-jwt-access-token-et-refresh-token)
    - [10.3 Authentification avec le Refresh Token](#103-authentification-avec-le-refresh-token)
    - [10.4 Authentification avec Client ID et Client Secret](#104-authentification-avec-client-id-et-client-secret-client-credentials)
    - [10.5 Tests automatisés](#105-tests-automatisés)
11. [Récapitulatif](#11-récapitulatif)
12. [Intégration avec Spring Boot](#12-intégration-avec-spring-boot)
13. [Dépannage](#13-dépannage)
14. [Bonnes pratiques de sécurité](#14-bonnes-pratiques-de-sécurité)
15. [Structure du dépôt](#15-structure-du-dépôt)

---

## 1. Présentation

Keycloak est un serveur open source de gestion des identités et des accès (IAM). Il implémente les protocoles **OpenID Connect** et **OAuth 2.0** et délivre des jetons **JWT**.

Ce document décrit pas à pas la configuration réalisée :

| Élément | Valeur |
|---------|--------|
| URL du serveur | `http://localhost:8080` |
| Realm | `my-realm` |
| Client (OpenID Connect) | `spring-app` |
| Rôles du realm | `admin`, `user` |
| Utilisateurs | `user1`, `user2` |

### Principe du flux OAuth 2.0

```mermaid
sequenceDiagram
    participant C as Client (Postman / spring-app)
    participant K as Keycloak (my-realm)
    participant R as Ressource protégée
    C->>K: POST /token (identifiants)
    K-->>C: access_token (JWT) + refresh_token
    C->>R: Requête + Authorization: Bearer access_token
    R->>K: Vérification de la signature (clés publiques JWKS)
    R-->>C: Réponse si le jeton et les rôles sont valides
    C->>K: POST /token (grant_type=refresh_token)
    K-->>C: Nouveaux jetons
```

## 2. Prérequis

- **Keycloak** installé en local (distribution ZIP ou conteneur Docker)
- **Java 17 ou supérieur** si Keycloak est lancé depuis la distribution ZIP
- **Postman** pour tester les requêtes d'authentification
- Un navigateur, et le site [jwt.io](https://jwt.io) pour décoder les jetons

## 3. Démarrer Keycloak

Depuis le dossier d'installation de Keycloak, en mode développement :

```bash
# Linux / macOS
bin/kc.sh start-dev

# Windows
bin\kc.bat start-dev
```

Ou avec Docker :

```bash
docker run -p 8080:8080 \
  -e KC_BOOTSTRAP_ADMIN_USERNAME=admin \
  -e KC_BOOTSTRAP_ADMIN_PASSWORD=admin \
  keycloak/keycloak:26.4 start-dev
```

> Avec Docker, le compte admin est créé par les variables `KC_BOOTSTRAP_ADMIN_*` : l'étape 4 n'est alors pas nécessaire. Changer ce mot de passe en dehors d'un environnement de test.

### Démarrage rapide (realm préconfiguré)

Le fichier [`docker-compose.yml`](docker-compose.yml) lance Keycloak et **importe automatiquement** le realm décrit dans [`realm/my-realm-realm.json`](realm/my-realm-realm.json) : client `spring-app`, rôles `admin` et `user`, utilisateurs `user1` et `user2` avec leurs rôles. Les étapes 4 à 9 sont alors déjà faites.

```bash
docker compose up -d                      # port 8080
KEYCLOAK_PORT=8180 docker compose up -d   # si le port 8080 est déjà utilisé
```

Comptes de test du realm importé (pour un usage local uniquement) :

| Élément | Valeur |
|---------|--------|
| Admin de la console | `admin` / `admin` |
| `user1` (rôle `admin`) | mot de passe `user1-pass` |
| `user2` (rôle `user`) | mot de passe `user2-pass` |
| Secret du client `spring-app` | `dev-secret-change-me` |

> Dans le realm importé, `spring-app` est directement un client confidentiel (configuration de la section 10.4). Il faut donc ajouter `client_secret` à toutes les requêtes, y compris le Password Grant et le Refresh Token. La collection Postman le fait déjà.

Pour vérifier tous les flux OAuth2 d'un coup (voir [section 10.5](#105-tests-automatisés)) :

```bash
./scripts/test-oauth2.sh
# ou, sur un autre port :
BASE_URL=http://localhost:8180 ./scripts/test-oauth2.sh
```

Keycloak est ensuite accessible sur **http://localhost:8080**.

## 4. Créer un compte Admin

Au premier accès à `http://localhost:8080`, Keycloak demande de créer un utilisateur administrateur. Renseigner le **nom d'utilisateur**, le **mot de passe** et sa confirmation, puis valider.

![Création du compte administrateur](images/01-admin-creation.png)

## 5. Créer un Realm

Un **realm** est un espace isolé qui regroupe ses propres utilisateurs, rôles, clients et identifiants.

1. Ouvrir la console d'administration, puis **Manage realms** → **Create realm**.
2. Saisir le nom du realm : `my-realm`.
3. Laisser l'option **Enabled** sur *On*, puis cliquer sur **Create**.

![Création du realm my-realm](images/02-create-realm.png)

## 6. Créer un client à sécuriser

Un **client** représente l'application qui demande l'authentification à Keycloak.

1. Dans `my-realm`, ouvrir **Clients** → **Create client**.
2. **Client type** : `OpenID Connect`.
3. **Client ID** : `spring-app`, puis **Next** et enregistrer.

![Création du client spring-app](images/03-create-client.png)

Dans l'onglet **Settings**, section **Capability config**, les flux suivants sont activés :

- **Standard flow**
- **Direct access grants** (nécessaire pour l'authentification avec identifiant et mot de passe via Postman)

![Capability config du client (Client authentication à Off)](images/12-client-capability-config.png)

Pour le test avec **Client ID et Client Secret** (section 10.4), le client est ensuite configuré ainsi :

- **Client authentication** : `On` (client confidentiel)
- **Service account roles** : activé

Le secret est alors disponible dans l'onglet **Credentials** du client.

![Client authentication activé et Service account roles](images/18-client-authentication-on.png)

## 7. Créer des utilisateurs

1. Ouvrir **Users** → **Add user**.
2. Renseigner le **Username**, l'**Email**, le **First name** et le **Last name**, puis cliquer sur **Create**.

![Formulaire de création d'un utilisateur](images/07-add-user.png)

Définir ensuite le mot de passe dans l'onglet **Credentials** → **Set password**.

> Pour utiliser le Password Grant avec ce mot de passe, désactiver l'option **Temporary**. Si elle reste sur *On*, Keycloak impose un changement de mot de passe à la première connexion et peut refuser la requête.

![Définition du mot de passe de user1](images/08-set-password.png)

Deux utilisateurs sont créés dans le realm :

| Username | Email | Prénom | Nom |
|----------|-------|--------|-----|
| `user1` | user1@example.com | User | One |
| `user2` | test@gmail.com | test | test |

![Liste des utilisateurs du realm](images/09-users-list.png)

## 8. Créer des rôles

Les rôles sont définis au niveau du realm : **Realm roles** → **Create role**.

1. Saisir le **Role name** (`user`, puis `admin`).
2. Cliquer sur **Save**. Le message *Role created* confirme la création.

![Création du rôle user](images/04-create-role-user.png)

![Rôle admin créé](images/05-role-admin-created.png)

La liste des rôles du realm contient désormais `admin` et `user`, en plus des rôles par défaut de Keycloak (`default-roles-my-realm`, `offline_access`, `uma_authorization`).

![Liste des rôles du realm](images/06-realm-roles-list.png)

## 9. Affecter les rôles aux utilisateurs

Pour chaque utilisateur :

1. Ouvrir **Users** → sélectionner l'utilisateur (par exemple `user1`).
2. Onglet **Role mapping** → **Assign role**.
3. Sélectionner le rôle souhaité (`admin` ou `user`) puis cliquer sur **Assign**.

| Utilisateur | Rôle affecté |
|-------------|--------------|
| `user1` | `admin` |
| `user2` | `user` |

Le rôle `admin` de `user1` apparaît dans le claim `realm_access.roles` de l'Access Token (voir [section 10.2](#102-analyse-des-jwt-access-token-et-refresh-token)).

## 10. Tests avec Postman

> Une collection prête à l'emploi est fournie : [`postman/keycloak-oauth2.postman_collection.json`](postman/keycloak-oauth2.postman_collection.json). L'importer dans Postman avec l'environnement [`postman/local.postman_environment.json`](postman/local.postman_environment.json), puis lancer les requêtes dans l'ordre (ou avec le *Collection Runner*). Les valeurs par défaut correspondent au realm importé. Les jetons sont enregistrés automatiquement et des tests vérifient chaque réponse : statut, durée de validité, rôle `admin` de `user1`, client `azp`, compte de service et UserInfo.
>
> La collection peut aussi être lancée en ligne de commande avec [Newman](https://github.com/postmanlabs/newman), comme le fait la CI :
>
> ```bash
> npx newman run postman/keycloak-oauth2.postman_collection.json -e postman/local.postman_environment.json
> ```

Toutes les requêtes ciblent le **token endpoint** du realm :

```
POST http://localhost:8080/realms/my-realm/protocol/openid-connect/token
```

En-tête commun : `Content-Type: application/x-www-form-urlencoded`. Les paramètres sont envoyés dans l'onglet **Body**, en mode `x-www-form-urlencoded`.

![Requête POST vers le token endpoint avec l'en-tête Content-Type](images/10-postman-token-request.png)

### 10.1 Authentification avec mot de passe (Password Grant)

| Clé | Valeur |
|-----|--------|
| `grant_type` | `password` |
| `username` | `user1` |
| `password` | mot de passe de `user1` |
| `client_id` | `spring-app` |

![Paramètres du Password Grant](images/11-postman-password-body.png)

Équivalent en ligne de commande :

```bash
curl -X POST "http://localhost:8080/realms/my-realm/protocol/openid-connect/token" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "grant_type=password" \
  -d "username=user1" \
  -d "password=<PASSWORD>" \
  -d "client_id=spring-app"
```

La réponse est **200 OK** et contient l'`access_token`, le `refresh_token` et leurs durées de validité :

- `expires_in` : **300 s** (5 minutes) pour l'Access Token
- `refresh_expires_in` : **1800 s** (30 minutes) pour le Refresh Token

![Réponse 200 OK avec l'Access Token et le Refresh Token](images/16-postman-password-response.png)

### 10.2 Analyse des JWT (Access Token et Refresh Token)

Un JWT se compose de trois parties séparées par un point : **Header**, **Payload** et **Signature**. Les jetons obtenus sont collés dans [jwt.io](https://jwt.io) pour être décodés.

Pour décoder un jeton sans le coller sur un site externe, le script [`scripts/decode_jwt.py`](scripts/decode_jwt.py) affiche son header et son payload :

```bash
python scripts/decode_jwt.py <ACCESS_TOKEN>
```

En plus du header et du payload, le script affiche un résumé : utilisateur, client, rôles du realm et date d'expiration (avec l'état *valide* ou *expiré*).

Le script est couvert par des tests unitaires (dossier [`tests/`](tests/)), lancés aussi par la CI :

```bash
python -m unittest discover -s tests -v
```

#### Access Token

**Header**

| Champ | Valeur | Signification |
|-------|--------|---------------|
| `alg` | `RS256` | Signature asymétrique RSA + SHA-256 |
| `typ` | `JWT` | Type du jeton |
| `kid` | identifiant de clé | Clé utilisée par Keycloak pour signer |

![Header de l'Access Token](images/13-jwt-access-header.png)

**Payload (claims principaux)**

| Claim | Description |
|-------|-------------|
| `exp` / `iat` | Dates d'expiration et d'émission |
| `jti` | Identifiant unique du jeton |
| `iss` | Émetteur : `http://localhost:8080/realms/my-realm` |
| `aud` | Audience : `account` |
| `sub` | Identifiant de l'utilisateur |
| `typ` | `Bearer` |
| `azp` | Client autorisé : `spring-app` |
| `sid` | Identifiant de la session |
| `realm_access.roles` | Rôles du realm : `offline_access`, `admin`, `uma_authorization`, `default-roles-my-realm` |
| `resource_access.account.roles` | Rôles du client `account` : `manage-account`, `manage-account-links`, `view-profile` |
| `scope` | `profile email` |
| `email_verified` | `false` |

![Payload de l'Access Token : rôles et claims](images/14-jwt-access-payload.png)

#### Refresh Token

**Header** : `alg` = `HS512` (signature symétrique HMAC + SHA-512), `typ` = `JWT`.

**Payload** : le claim `typ` vaut `Refresh`. On retrouve l'émetteur (`iss`), l'utilisateur (`sub`), le client (`azp` = `spring-app`), la session (`sid`) et les scopes. Son audience (`aud`) est le realm lui-même, car ce jeton n'est destiné qu'à Keycloak.

![Header et payload du Refresh Token](images/15-jwt-refresh-token.png)

#### Comparaison

| | Access Token | Refresh Token |
|---|---|---|
| Usage | Accéder aux ressources protégées | Obtenir un nouvel Access Token |
| `typ` | `Bearer` | `Refresh` |
| Algorithme | `RS256` | `HS512` |
| Durée | 300 s | 1800 s |
| Contenu | Rôles et informations utilisateur | Informations de session |

### 10.3 Authentification avec le Refresh Token

Quand l'Access Token expire, le Refresh Token permet d'en obtenir un nouveau sans ressaisir le mot de passe.

| Clé | Valeur |
|-----|--------|
| `grant_type` | `refresh_token` |
| `client_id` | `spring-app` |
| `refresh_token` | valeur du Refresh Token reçu à l'étape 10.1 |

```bash
curl -X POST "http://localhost:8080/realms/my-realm/protocol/openid-connect/token" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "grant_type=refresh_token" \
  -d "client_id=spring-app" \
  -d "refresh_token=<REFRESH_TOKEN>"
```

La réponse est **200 OK** : un nouvel `access_token` et un nouveau `refresh_token` sont émis.

![Obtention de nouveaux jetons avec le Refresh Token](images/17-postman-refresh-token.png)

### 10.4 Authentification avec Client ID et Client Secret (Client Credentials)

Ce flux est destiné à la communication de **service à service**, sans utilisateur. Il nécessite un client confidentiel (**Client authentication** = *On*) avec **Service account roles** activé (voir [section 6](#6-créer-un-client-à-sécuriser)).

| Clé | Valeur |
|-----|--------|
| `grant_type` | `client_credentials` |
| `client_id` | `spring-app` |
| `client_secret` | secret de l'onglet **Credentials** du client |

```bash
curl -X POST "http://localhost:8080/realms/my-realm/protocol/openid-connect/token" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "grant_type=client_credentials" \
  -d "client_id=spring-app" \
  -d "client_secret=<CLIENT_SECRET>"
```

La réponse est **200 OK** et contient un `access_token` au nom du compte de service du client.

![Authentification avec Client ID et Client Secret](images/19-postman-client-credentials.png)

> Le Client Secret est une donnée sensible : il ne doit jamais être publié dans un dépôt public. En cas d'exposition, le régénérer depuis l'onglet **Credentials**.

### 10.5 Tests automatisés

Le script [`scripts/test-oauth2.sh`](scripts/test-oauth2.sh) rejoue tous les tests précédents avec `curl` contre le realm importé et vérifie :

| Test | Résultat attendu |
|------|------------------|
| Password Grant de `user1` | `200`, `access_token` et `refresh_token` présents, `expires_in` = 300 |
| Contenu de l'Access Token | `iss` correct, `azp` = `spring-app`, rôle `admin` pour `user1` |
| Rôle de `user2` | rôle `user` présent, rôle `admin` absent |
| Refresh Token | `200` et nouvel `access_token` |
| Client Credentials | `200` et pas de `refresh_token` |
| UserInfo | `200` et `preferred_username` = `user1` |
| Mauvais mot de passe | refusé (`401`) |
| Mauvais Client Secret | refusé (`401`) |

```bash
./scripts/test-oauth2.sh
```

Les variables `BASE_URL`, `REALM`, `CLIENT_ID` et `CLIENT_SECRET` permettent de cibler une autre instance. Le script nécessite `bash`, `curl` et `python3`.

Ces tests tournent aussi automatiquement sur GitHub à chaque push, grâce au workflow [`.github/workflows/ci.yml`](.github/workflows/ci.yml) : il démarre Keycloak avec Docker Compose, attend que le realm soit disponible, lance le script puis exécute la collection Postman avec Newman.

## 11. Récapitulatif

| Étape | Résultat |
|-------|----------|
| Démarrage de Keycloak | Serveur accessible sur `localhost:8080` |
| Compte Admin | Administrateur créé |
| Realm | `my-realm` |
| Client | `spring-app` (OpenID Connect) |
| Utilisateurs | `user1`, `user2` |
| Rôles | `admin`, `user` |
| Password Grant | Access Token et Refresh Token obtenus |
| Analyse des JWT | Rôles et claims vérifiés |
| Refresh Token | Nouveaux jetons obtenus |
| Client Credentials | Access Token obtenu avec Client ID et Secret |

### Endpoints utiles

| Usage | URL |
|-------|-----|
| Console d'administration | `http://localhost:8080/admin/master/console/` |
| Token endpoint | `http://localhost:8080/realms/my-realm/protocol/openid-connect/token` |
| Configuration OpenID | `http://localhost:8080/realms/my-realm/.well-known/openid-configuration` |

## 12. Intégration avec Spring Boot

Pour qu'une API Spring Boot accepte les Access Tokens émis par `my-realm`, elle est configurée en **Resource Server**.

Dépendance Maven :

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
```

`application.yml` :

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: http://localhost:8080/realms/my-realm
```

Spring lit ainsi la configuration OpenID du realm et vérifie la signature des jetons avec les clés publiques de Keycloak. Les rôles du realm se trouvent dans le claim `realm_access.roles` : il faut un convertisseur pour les transformer en autorités Spring (`ROLE_admin`, `ROLE_user`) :

```java
@Bean
public JwtAuthenticationConverter jwtAuthenticationConverter() {
    JwtAuthenticationConverter converter = new JwtAuthenticationConverter();
    converter.setJwtGrantedAuthoritiesConverter(jwt -> {
        Map<String, Object> realmAccess = jwt.getClaim("realm_access");
        if (realmAccess == null) return List.of();
        @SuppressWarnings("unchecked")
        List<String> roles = (List<String>) realmAccess.get("roles");
        return roles.stream()
                .map(role -> (GrantedAuthority) new SimpleGrantedAuthority("ROLE_" + role))
                .toList();
    });
    return converter;
}
```

Les endpoints peuvent ensuite être protégés par rôle, par exemple avec `@PreAuthorize("hasRole('admin')")`.

## 13. Dépannage

| Erreur | Cause probable | Solution |
|--------|----------------|----------|
| `401 invalid_grant` : *Account is not fully set up* | Mot de passe défini comme **Temporary** | Redéfinir le mot de passe avec **Temporary** sur *Off* |
| `401 invalid_grant` : *Invalid user credentials* | Mauvais identifiant ou mot de passe | Vérifier `username` et `password` |
| `400 unauthorized_client` : *Client not allowed for direct access grants* | **Direct access grants** désactivé | L'activer dans **Capability config** du client |
| `401 unauthorized_client` : *Invalid client credentials* | `client_secret` absent ou incorrect pour un client confidentiel | Copier le secret depuis l'onglet **Credentials** |
| `400 unauthorized_client` avec `client_credentials` | **Service account roles** désactivé | L'activer dans **Capability config** |
| `400 invalid_grant` : *Token is not active* | Refresh Token expiré (plus de 1800 s) | Refaire une authentification par mot de passe |
| `403` sur `/userinfo` | Access Token obtenu sans le scope `openid` | Ajouter `scope=openid` à la demande de jeton |
| `404` sur le token endpoint | Nom du realm incorrect dans l'URL | Vérifier `/realms/my-realm/...` |

## 14. Bonnes pratiques de sécurité

- **Password Grant** : utilisé ici uniquement pour les tests. Il est déprécié par OAuth 2.1 ; pour une application web, préférer le flux **Authorization Code + PKCE**.
- **Durée des jetons** : garder des Access Tokens courts (5 minutes ici) et s'appuyer sur le Refresh Token.
- **Secrets** : ne jamais publier un Client Secret ni un mot de passe dans un dépôt ; utiliser des variables d'environnement ou un coffre-fort de secrets.
- **HTTPS** : `start-dev` sert à tester en local. En production, lancer Keycloak avec `start`, en HTTPS et avec un nom d'hôte configuré.
- **Moindre privilège** : n'attribuer à chaque utilisateur et à chaque compte de service que les rôles nécessaires.
- **Vérification côté API** : toujours vérifier la signature, l'émetteur (`iss`) et l'expiration (`exp`) du jeton, ce que fait le Resource Server de Spring.

## 15. Structure du dépôt

```
.
├── README.md                                   # Ce guide
├── docker-compose.yml                          # Keycloak + import automatique du realm
├── realm/
│   └── my-realm-realm.json                     # Realm : client, rôles et utilisateurs
├── postman/
│   ├── keycloak-oauth2.postman_collection.json # Collection Postman des flux OAuth2
│   └── local.postman_environment.json          # Environnement Postman local
├── scripts/
│   ├── test-oauth2.sh                          # Tests automatisés de bout en bout
│   └── decode_jwt.py                           # Décodage local d'un JWT
├── tests/
│   └── test_decode_jwt.py                      # Tests unitaires du décodeur JWT
├── .github/workflows/
│   └── ci.yml                                  # CI : lance les tests à chaque push
└── images/                                     # Captures d'écran des étapes
```
