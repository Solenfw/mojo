"""
"Sign in with Google": checks the ID token Google Identity Services gives the browser and says whose it is.
Blocking (it may fetch Google's public keys): call it via anyio.to_thread.
"""

from dataclasses import dataclass

from google.auth.exceptions import TransportError
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token


class InvalidGoogleTokenError(Exception):
    """Not a valid Google ID token for this app (forged, expired, another app's), or an unverified email."""


class GoogleUnreachableError(Exception):
    """Google's keys couldn't be fetched to check the token."""


@dataclass(frozen=True)
class GoogleIdentity:
    google_id: str  # "sub": stable for the account, unlike the email
    email: str
    full_name: str | None


def verify(token: str, client_id: str) -> GoogleIdentity:
    """Google's signature, issuer, expiry and audience (our client ID) are checked before anything is read."""
    try:
        claims = id_token.verify_oauth2_token(token, google_requests.Request(), audience=client_id)
    except TransportError as exc:
        raise GoogleUnreachableError(str(exc)) from exc
    except ValueError as exc:
        raise InvalidGoogleTokenError(str(exc)) from exc
    if not claims.get("email_verified") or not claims.get("email"):
        raise InvalidGoogleTokenError("Google hasn't verified this account's email.")
    name = str(claims.get("name") or "").strip()
    return GoogleIdentity(str(claims["sub"]), str(claims["email"]).lower(), name[:100] or None)
