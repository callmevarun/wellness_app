"""Checks that a token really came from Google. Nothing here touches the database."""
from django.conf import settings
from google.auth import exceptions                      # the error types the library raises
from google.auth.transport import requests              # how the library downloads Google's public keys
from google.oauth2 import id_token                      # the token checker


class InvalidGoogleToken(Exception):
    """Forged, expired, or made for another app."""


class GoogleUnavailable(Exception):
    """Sign-in is not configured, or Google can't be reached."""


def verify_credential(credential):
    if not settings.GOOGLE_CLIENT_ID:                   # no id configured: the feature is off
        raise GoogleUnavailable()
    try:
        return id_token.verify_oauth2_token(            # checks signature, expiry, issuer and audience
            credential, requests.Request(), settings.GOOGLE_CLIENT_ID,
            clock_skew_in_seconds=10,                   # tolerate a slightly wrong server clock
        )
    except exceptions.TransportError:                   # network problem; must come before GoogleAuthError
        raise GoogleUnavailable()
    except (ValueError, exceptions.GoogleAuthError):    # anything wrong with the token itself
        raise InvalidGoogleToken()