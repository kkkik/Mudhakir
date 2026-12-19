"""Validate Apple provisioning data without printing certificate or device details."""

import datetime
import hashlib
import os
import plistlib
import re
import sys
import uuid
from pathlib import Path


def signing_values(directory: Path, requested: str) -> dict[str, str]:
    data = plistlib.loads((directory / "app.plist").read_bytes())
    now = datetime.datetime.now(datetime.UTC).replace(tzinfo=None)
    if data["ExpirationDate"] <= now or "iOS" not in data["Platform"]:
        raise SystemExit("ملف التعريف منتهي أو لا يخص iOS / Expired or non-iOS profile")
    if not data.get("ProvisionedDevices"):
        raise SystemExit("يلزم ملف لأجهزة مسجلة / Supply a Development or Ad Hoc profile")
    team = data["TeamIdentifier"][0]
    raw = data["Entitlements"]["application-identifier"].split(".", 1)[1]
    bundle = requested or (raw.rstrip("*") + "mudhakir.beta" if raw.endswith("*") else raw)
    if not re.fullmatch("[A-Za-z0-9-]+(?:[.][A-Za-z0-9-]+)+", bundle) or not (
        raw == bundle or (raw.endswith("*") and bundle.startswith(raw[:-1]))
    ):
        raise SystemExit("معرّف التطبيق لا يطابق الملف / Bundle ID does not match the profile")
    identities = (directory / "identities").read_text().upper()
    for certificate in data["DeveloperCertificates"]:
        # Match the fingerprint format emitted by the macOS security utility.
        fingerprint = hashlib.sha1(certificate, usedforsecurity=False).hexdigest().upper()
        if fingerprint in identities:
            return {
                "team": team,
                "identity": fingerprint,
                "uuid": str(uuid.UUID(data["UUID"])).upper(),
                "bundle": bundle,
            }
    raise SystemExit("لا توجد شهادة متطابقة / Signing identity and profile do not match")


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    for filename, value in signing_values(
        folder, os.environ.get("REQUESTED_ID", "").strip()
    ).items():
        (folder / filename).write_text(value)
