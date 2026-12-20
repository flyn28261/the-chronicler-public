"""Publisher-only local utility. Only release-public.json should be shared."""
import base64
import getpass
import json
import os
from pathlib import Path
import sys

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import build_feed
from release_trust import payload, verify


def load_key(directory):
    path = directory / "publisher-private.pem"
    if path.is_file():
        key = serialization.load_pem_private_key(
            path.read_bytes(), password=getpass.getpass("Signing password: ").encode()
        )
        if not isinstance(key, Ed25519PrivateKey):
            raise ValueError()
        return key
    if (ROOT / "publisher.pub").exists():
        raise RuntimeError("Restore your original encrypted key before signing.")
    print("Choose a unique signing password of at least 16 characters. Store it in your password manager.")
    password = getpass.getpass("New signing password (typing is hidden): ")
    if len(password) < 16 or password != getpass.getpass("Repeat password: "):
        raise ValueError()
    key = Ed25519PrivateKey.generate()
    private = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                serialization.BestAvailableEncryption(password.encode()))
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    with path.open("xb") as f:
        f.write(private)
    print("Back up this encrypted key privately:", path)
    return key


def sign(root, key, feed):
    public = base64.b64encode(key.public_key().public_bytes_raw()).decode("ascii")
    proof = {"version": feed["version"], "public_key": public,
             "signature": base64.b64encode(key.sign(payload(feed))).decode("ascii")}
    pin = root / "publisher.pub"
    if not pin.exists():
        with pin.open("x", encoding="ascii") as f:
            f.write(public + "\n")
    verify(feed, proof, root)
    out = root / "release-public.json"
    out.write_text(json.dumps(proof, indent=2) + "\n", encoding="ascii")
    return out


if __name__ == "__main__":
    try:
        feed = json.loads((ROOT / "update.json").read_text(encoding="utf-8"))
        if build_feed.build(ROOT, feed["notes"]) != feed:
            raise RuntimeError("Release files changed. Stop and review the source.")
        print("Only sign a release you personally trust and have reviewed.")
        print("Release", feed["version"], "with", len(feed["files"]), "runtime files.")
        if input("Type SIGN to continue: ").strip() != "SIGN":
            sys.exit("Canceled.")
        key = load_key(Path(os.environ["LOCALAPPDATA"]) / "ChroniclerPublisher")
        print("Success. Share only this public file:", sign(ROOT, key, feed))
    except (OSError, ValueError, TypeError, KeyError, RuntimeError, KeyboardInterrupt) as e:
        sys.exit("Signing stopped. Verify the files, signing password and key backup.")
