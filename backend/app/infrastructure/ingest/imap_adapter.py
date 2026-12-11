"""IMAP Email-to-DMS adapter extracting unread message attachments."""

import email
import imaplib

from app.application.ports import EmailAttachmentItem


class ImapEmailIngestAdapter:
    """EmailIngestPort implementation using Python's standard imaplib over TLS."""

    def fetch_unread_attachments(
        self, host: str, port: int, username: str, password: str
    ) -> list[EmailAttachmentItem]:
        """Connect to IMAP inbox, read UNSEEN messages, and extract attachments."""
        items: list[EmailAttachmentItem] = []
        with imaplib.IMAP4_SSL(host, port) as mailbox:
            mailbox.login(username, password)
            mailbox.select("INBOX")
            status, data = mailbox.search(None, "UNSEEN")
            if status != "OK" or not data or not data[0]:
                return items

            for msg_num in data[0].split():
                _, msg_data = mailbox.fetch(msg_num, "(RFC822)")
                if not msg_data or not isinstance(msg_data[0], tuple):
                    continue
                parsed = email.message_from_bytes(msg_data[0][1])
                for part in parsed.walk():
                    if part.get_content_maintype() == "multipart":
                        continue
                    filename = part.get_filename()
                    if not filename:
                        continue
                    payload = part.get_payload(decode=True)
                    if payload:
                        items.append(
                            EmailAttachmentItem(
                                filename=filename,
                                mime_type=part.get_content_type() or "application/octet-stream",
                                content=payload,
                            )
                        )
        return items
