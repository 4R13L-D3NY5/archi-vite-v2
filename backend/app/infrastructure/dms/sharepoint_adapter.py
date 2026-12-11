"""Microsoft SharePoint / OneDrive Graph API adapter implementing DmsProviderPort."""

import httpx

from app.application.ports import ExternalDocumentItem
from app.domain.entities import DocumentSource, IntegrationConnection
from app.domain.exceptions import ValidationError


class SharePointGraphAdapter:
    """Sync incremental delta changes and files from Microsoft Graph Drive API."""

    _GRAPH_BASE = "https://graph.microsoft.com/v1.0"

    def __init__(self, http_client: httpx.Client | None = None) -> None:
        self._client = http_client

    def _get_client(self) -> httpx.Client:
        return self._client or httpx.Client(timeout=30.0)

    def _drive_prefix(self, connection: IntegrationConnection) -> str:
        if connection.base_url and connection.base_url.strip():
            site_or_path = connection.base_url.strip().rstrip("/")
            if site_or_path.startswith("http"):
                return site_or_path
            return f"{self._GRAPH_BASE}/sites/{site_or_path}/drive"
        return f"{self._GRAPH_BASE}/me/drive"

    def _headers(self, connection: IntegrationConnection) -> dict[str, str]:
        return {"Authorization": f"Bearer {connection.access_token}"}

    def list_changes(
        self, connection: IntegrationConnection, cursor: str | None = None
    ) -> tuple[list[ExternalDocumentItem], str | None]:
        """Fetch delta changes from SharePoint/OneDrive drive."""
        prefix = self._drive_prefix(connection)
        url = cursor if (cursor and cursor.startswith("http")) else f"{prefix}/root/delta"
        params = {"token": cursor} if (cursor and not cursor.startswith("http")) else None

        client = self._get_client()
        close_after = self._client is None
        try:
            resp = client.get(url, params=params, headers=self._headers(connection))
            resp.raise_for_status()
            data = resp.json()
        finally:
            if close_after:
                client.close()

        items: list[ExternalDocumentItem] = []
        for entry in data.get("value", []):
            if "folder" in entry or "deleted" in entry:
                continue
            file_info = entry.get("file") or {}
            items.append(
                ExternalDocumentItem(
                    external_id=entry["id"],
                    title=entry.get("name", "untitled"),
                    mime_type=file_info.get("mimeType", "application/octet-stream"),
                    size_bytes=int(entry.get("size", 0)),
                    source=DocumentSource.SHAREPOINT,
                )
            )

        next_cursor = data.get("@odata.deltaLink") or data.get("@odata.nextLink") or cursor
        return items, next_cursor

    def download_content(
        self, connection: IntegrationConnection, external_id: str
    ) -> bytes:
        """Download binary bytes for a SharePoint/OneDrive item ID."""
        if not external_id.strip():
            raise ValidationError("external_id cannot be empty.")

        prefix = self._drive_prefix(connection)
        client = self._get_client()
        close_after = self._client is None
        try:
            resp = client.get(
                f"{prefix}/items/{external_id}/content",
                headers=self._headers(connection),
                follow_redirects=True,
            )
            resp.raise_for_status()
            return resp.content
        finally:
            if close_after:
                client.close()
