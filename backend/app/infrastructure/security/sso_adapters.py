"""OIDC SSO provider adapter for Google Workspace and Microsoft Entra ID."""

from urllib.parse import urlencode

import httpx

from app.domain.exceptions import UnauthorizedActionError, ValidationError


_OIDC_PROVIDERS = {
    "google": {
        "auth_url": "https://accounts.google.com/o/oauth2/v2/auth",
        "token_url": "https://oauth2.googleapis.com/token",
        "userinfo_url": "https://openidconnect.googleapis.com/v1/userinfo",
        "scope": "openid email profile",
    },
    "microsoft": {
        "auth_url": "https://login.microsoftonline.com/common/oauth2/v2.0/authorize",
        "token_url": "https://login.microsoftonline.com/common/oauth2/v2.0/token",
        "userinfo_url": "https://graph.microsoft.com/oidc/userinfo",
        "scope": "openid email profile",
    },
}


class OidcSsoProvider:
    """Exchange OIDC authorization codes for verified corporate email addresses."""

    def __init__(self, http_client: httpx.Client | None = None) -> None:
        self._client = http_client

    def build_authorize_url(
        self, provider: str, client_id: str, redirect_uri: str, state: str
    ) -> str:
        cfg = _OIDC_PROVIDERS.get(provider.lower())
        if cfg is None:
            raise ValidationError(f"Unsupported SSO provider '{provider}'.")
        if not client_id.strip():
            raise ValidationError("SSO client_id is not configured.")
        query = urlencode(
            {
                "client_id": client_id,
                "redirect_uri": redirect_uri,
                "response_type": "code",
                "scope": cfg["scope"],
                "state": state,
            }
        )
        return f"{cfg['auth_url']}?{query}"

    def exchange_code_for_email(
        self,
        provider: str,
        code: str,
        client_id: str,
        client_secret: str,
        redirect_uri: str,
    ) -> str:
        cfg = _OIDC_PROVIDERS.get(provider.lower())
        if cfg is None:
            raise ValidationError(f"Unsupported SSO provider '{provider}'.")

        client = self._client or httpx.Client(timeout=20.0)
        close_after = self._client is None
        try:
            token_resp = client.post(
                cfg["token_url"],
                data={
                    "grant_type": "authorization_code",
                    "code": code,
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "redirect_uri": redirect_uri,
                },
            )
            if token_resp.status_code >= 400:
                raise UnauthorizedActionError("SSO authorization code exchange failed.")
            access_token = token_resp.json().get("access_token")
            if not access_token:
                raise UnauthorizedActionError("SSO provider did not return an access token.")

            user_resp = client.get(
                cfg["userinfo_url"],
                headers={"Authorization": f"Bearer {access_token}"},
            )
            user_resp.raise_for_status()
            email = user_resp.json().get("email")
            if not email:
                raise UnauthorizedActionError("SSO profile missing verified email.")
            return email.strip().lower()
        finally:
            if close_after:
                client.close()
