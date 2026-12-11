"""HMAC-SHA256 signed outbound webhook dispatcher."""

import hashlib
import hmac
import json
from typing import Any

import httpx

from app.domain.entities import WebhookDelivery, WebhookSubscription


def sign_webhook_payload(secret: str, body_bytes: bytes) -> str:
    """Compute X-Archivite-Signature HMAC-SHA256 header value."""
    digest = hmac.new(secret.encode("utf-8"), body_bytes, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


class HmacWebhookDispatcher:
    """WebhookDispatcherPort implementation sending signed JSON POST requests."""

    def __init__(self, http_client: httpx.Client | None = None) -> None:
        self._client = http_client

    def dispatch(
        self, subscription: WebhookSubscription, event: str, payload: dict[str, Any]
    ) -> WebhookDelivery:
        body_bytes = json.dumps(
            {"event": event, "tenant_id": str(subscription.tenant_id), "data": payload},
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8")
        signature = sign_webhook_payload(subscription.secret, body_bytes)

        client = self._client or httpx.Client(timeout=10.0)
        close_after = self._client is None
        try:
            resp = client.post(
                subscription.url,
                content=body_bytes,
                headers={
                    "Content-Type": "application/json",
                    "X-Archivite-Event": event,
                    "X-Archivite-Signature": signature,
                },
            )
            return WebhookDelivery(
                tenant_id=subscription.tenant_id,
                subscription_id=subscription.id,
                event=event,
                status_code=resp.status_code,
                success=200 <= resp.status_code < 300,
                response_body=resp.text[:500],
            )
        except Exception as exc:
            return WebhookDelivery(
                tenant_id=subscription.tenant_id,
                subscription_id=subscription.id,
                event=event,
                status_code=0,
                success=False,
                response_body=str(exc)[:500],
            )
        finally:
            if close_after:
                client.close()
