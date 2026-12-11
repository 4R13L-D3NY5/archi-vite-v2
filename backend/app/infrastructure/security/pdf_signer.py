"""Cryptographic PDF signature adapter using pyHanko (PAdES / PKCS#7)."""

import hashlib
from datetime import datetime, timedelta, timezone
from io import BytesIO

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from pyhanko.sign import signers
from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter

from app.application.ports import SignatureResult


def _build_ephemeral_signer(signer_email: str) -> signers.SimpleSigner:
    """Create an RSA-2048 keypair and self-signed X.509 cert for PAdES signing."""
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    now = datetime.now(timezone.utc)
    subject = issuer = x509.Name(
        [
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "archi-vite-v2"),
            x509.NameAttribute(NameOID.COMMON_NAME, signer_email),
        ]
    )
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=365))
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )

    from asn1crypto import keys as asn1_keys, x509 as asn1_x509

    cert_der = cert.public_bytes(serialization.Encoding.DER)
    key_der = key.private_bytes(
        serialization.Encoding.DER,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    return signers.SimpleSigner(
        signing_cert=asn1_x509.Certificate.load(cert_der),
        signing_key=asn1_keys.PrivateKeyInfo.load(key_der),
        cert_registry=None,
    )


class PyHankoSignatureAdapter:
    """SignaturePort implementation embedding cryptographic PKCS#7 signatures in PDFs."""

    def sign_pdf(
        self, pdf_bytes: bytes, signer_email: str, reason: str
    ) -> SignatureResult:
        """Sign pdf_bytes incrementally with pyHanko and return signed PDF + SHA-256."""
        signer = _build_ephemeral_signer(signer_email)
        writer = IncrementalPdfFileWriter(BytesIO(pdf_bytes), strict=False)
        meta = signers.PdfSignatureMetadata(
            field_name="ArchiviteSignature",
            reason=reason,
            name=signer_email,
        )
        out = BytesIO()
        signers.sign_pdf(writer, meta, signer=signer, output=out)
        signed_bytes = out.getvalue()
        digest = hashlib.sha256(signed_bytes).hexdigest()
        return SignatureResult(
            signed_pdf_bytes=signed_bytes,
            content_sha256=digest,
            signer_label=signer_email,
            signed_at=datetime.now(timezone.utc),
        )
