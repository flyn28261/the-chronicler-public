"""Verify the release metadata with the publisher key shipped in the trusted installation."""
import base64
import json
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey


class UntrustedRelease(Exception):
    pass


def payload(feed):
    fields = {k: v for k, v in feed.items() if k != "_proof"}
    return b"The-Chronicler desktop feed v1\n" + json.dumps(
        fields, sort_keys=True, separators=(",", ":"), ensure_ascii=True
    ).encode("ascii")


def verify(feed, proof, base):
    try:
        pinned = (base / "publisher.pub").read_text(encoding="ascii").strip()
        if proof["public_key"] != pinned or proof["version"] != feed["version"]:
            raise UntrustedRelease()
        public = Ed25519PublicKey.from_public_bytes(base64.b64decode(pinned, validate=True))
        public.verify(base64.b64decode(proof["signature"], validate=True), payload(feed))
    except (InvalidSignature, OSError, KeyError, ValueError, TypeError) as exc:
        raise UntrustedRelease() from exc
