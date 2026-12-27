"""Sign-in with Google by OpenID Connect: the authorization code flow with PKCE (ADR-030)."""

import base64
import hashlib
import secrets
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode

import httpx2
import jwt

from sentinel.accounts.domain import Identity

ISSUER = "https://accounts.google.com"
# Google documents both spellings.
_ISSUERS = [ISSUER, "accounts.google.com"]
_AUTHORIZE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
_TOKEN_URL = "https://oauth2.googleapis.com/token"  # noqa: S105 - an address
_KEYS_URL = "https://www.googleapis.com/oauth2/v3/certs"
_CLOCK_SKEW_SECONDS = 60


class SignInError(Exception):
    """Google's answer does not prove who the person is. The message is for the log."""


@dataclass(frozen=True, slots=True)
class Attempt:
    """The secrets of one sign-in. They wait in the person's browser until Google sends them back."""

    # Ties Google's answer to the browser that asked.
    state: str
    # Ties the ID token to this attempt.
    nonce: str
    # Proves to Google that the code is used by whoever asked for it.
    verifier: str

    @classmethod
    def new(cls) -> "Attempt":
        return cls(*(secrets.token_urlsafe(32) for _ in range(3)))


@dataclass(frozen=True)
class GoogleClient:
    client_id: str
    client_secret: str
    redirect_uri: str
    http: httpx2.Client

    def address(self, attempt: Attempt) -> str:
        """Where to send the browser."""
        digest = hashlib.sha256(attempt.verifier.encode()).digest()
        query = {
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "response_type": "code",
            "scope": "openid email profile",
            "state": attempt.state,
            "nonce": attempt.nonce,
            "code_challenge": base64.urlsafe_b64encode(digest).rstrip(b"=").decode(),
            "code_challenge_method": "S256",
            # Lets a person with several accounts choose each time.
            "prompt": "select_account",
        }
        return f"{_AUTHORIZE_URL}?{urlencode(query)}"

    def identify(self, code: str, attempt: Attempt) -> Identity:
        """Exchange the code for an ID token, and check it."""
        form = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "code": code,
            "code_verifier": attempt.verifier,
            "grant_type": "authorization_code",
            "redirect_uri": self.redirect_uri,
        }
        try:
            token = self._json(self.http.post(_TOKEN_URL, data=form))["id_token"]
            keys = jwt.PyJWKSet.from_dict(self._json(self.http.get(_KEYS_URL)))
            key = keys[jwt.get_unverified_header(token)["kid"]]
            claims = jwt.decode(
                token,
                key,
                algorithms=["RS256"],
                audience=self.client_id,
                issuer=_ISSUERS,
                leeway=_CLOCK_SKEW_SECONDS,
                options={"require": ["exp", "iat", "iss", "aud", "sub", "nonce"]},
            )
        except (httpx2.HTTPError, jwt.PyJWTError, KeyError, TypeError, ValueError) as error:
            raise SignInError(f"{type(error).__name__}: {error}") from error
        if not secrets.compare_digest(str(claims["nonce"]).encode(), attempt.nonce.encode()):
            raise SignInError("The ID token belongs to another attempt.")
        return _identity(claims)

    @staticmethod
    def _json(response: httpx2.Response) -> Any:
        if not response.is_success:
            # Without the body, which may repeat what was sent.
            raise SignInError(f"{response.url.host} answered HTTP {response.status_code}.")
        return response.json()


def _identity(claims: dict[str, Any]) -> Identity:
    email = str(claims.get("email") or "").lower()
    # Google vouches for who holds an address only for its own mail and for organizations that it hosts.
    vouched = claims.get("email_verified") is True and (email.endswith("@gmail.com") or "hd" in claims)
    return Identity(
        issuer=ISSUER,
        subject=claims["sub"],
        name=str(claims.get("name") or email or "Unnamed"),
        email=email if vouched else None,
    )
