#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Read-only APK identity preflight; does not install, uninstall or modify an APK."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def command(*args):
    result = subprocess.run([str(a) for a in args], capture_output=True,
                            text=True, encoding="utf-8", errors="replace", timeout=180)
    if result.returncode != 0:
        raise ValueError(f"{Path(args[0]).name} failed: {result.stderr.strip() or result.stdout.strip()}")
    return result.stdout


def parse_identity(badging, verified):
    line = next((s for s in badging.splitlines() if s.startswith("package: ")), "")
    attributes = dict(re.findall(r"([a-zA-Z][a-zA-Z0-9]*)='([^']*)'", line))
    name = attributes.get("name", "")
    code = attributes.get("versionCode", "")
    major = attributes.get("versionCodeMajor", "0")
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+", name):
        raise ValueError("Missing or invalid application ID")
    if not code.isdecimal() or not major.isdecimal() or int(code) >= 2**32:
        raise ValueError("Missing or invalid APK version code")
    count = re.search(r"(?m)^Number of signers:\s*(\d+)\s*$", verified)
    signers = re.findall(r"(?m)^Signer #(\d+) certificate SHA-256 digest:\s*([0-9a-fA-F]{64})\s*$", verified)
    if not re.search(r"(?m)^Verifies\s*$", verified) or not count or not signers:
        raise ValueError("APK signature did not verify or has no identified signers")
    n = int(count.group(1))
    if n != len(signers) or {int(i) for i, _ in signers} != set(range(1, n + 1)):
        raise ValueError("Ambiguous signer count")
    certificates = sorted(d.lower() for _, d in signers)
    if len(set(certificates)) != n:
        raise ValueError("Repeated signer certificate")
    return {"applicationId": name, "versionCode": int(code) + (int(major) << 32),
            "versionName": attributes.get("versionName", ""), "certificateSha256": certificates}


def inspect_apk(apk, tools):
    apk = Path(apk).resolve(strict=True)
    if not apk.is_file():
        raise ValueError("APK must be a regular file")
    badging = command(tools / "aapt", "dump", "badging", apk)
    signature = command(tools / "apksigner", "verify", "--verbose", "--print-certs", apk)
    result = parse_identity(badging, signature)
    result["sha256"] = sha256(apk)
    result["bytes"] = apk.stat().st_size
    return result


def compare(old, new):
    if old["applicationId"] != new["applicationId"]:
        decision = "SIDE_BY_SIDE_REQUIRED"
    elif old["certificateSha256"] != new["certificateSha256"]:
        decision = "SIGNER_MISMATCH_STOP"
    elif new["versionCode"] < old["versionCode"]:
        decision = "DOWNGRADE_STOP"
    elif new["versionCode"] == old["versionCode"]:
        decision = "SAME_VERSION_REINSTALL_CANDIDATE"
    else:
        decision = "UPGRADE_CANDIDATE"
    return {"decision": decision, "deviceTested": False,
            "automaticDataMigrationVerified": False,
            "note": "Identity only; do not uninstall or clear old data. "
                    "Preserve/export user files and verify signed artifact on device. "
                    "Certificate rotations/lineage are intentionally not certified."}


def self_test():
    def fake(name="io.example.app", code=26, cert="a"*64):
        return parse_identity(f"package: name='{name}' versionCode='{code}' versionName='x'\n",
                              f"Verifies\nNumber of signers: 1\nSigner #1 certificate SHA-256 digest: {cert}\n")
    old = fake()
    cases = [
        (fake(name="io.example.new"), "SIDE_BY_SIDE_REQUIRED"),
        (fake(cert="b"*64), "SIGNER_MISMATCH_STOP"),
        (fake(code=25), "DOWNGRADE_STOP"),
        (fake(), "SAME_VERSION_REINSTALL_CANDIDATE"),
        (fake(code=27), "UPGRADE_CANDIDATE"),
        (fake(name="io.example.new", cert="b"*64, code=1), "SIDE_BY_SIDE_REQUIRED"),
    ]
    for new, expected in cases:
        r = compare(old, new)
        assert r["decision"] == expected and not r["deviceTested"] and not r["automaticDataMigrationVerified"]
    for bad, verified in [
        ("", "Verifies"),
        ("package: name='one' versionCode='26'", "Verifies"),
        ("package: name='io.example.app' versionCode='bad'", "Verifies"),
        ("package: name='io.example.app' versionCode='26'", "DOES NOT VERIFY"),
        ("package: name='io.example.app' versionCode='26'", "Verifies\nNumber of signers: 2\nSigner #1 certificate SHA-256 digest: " + "a"*64),
    ]:
        try:
            parse_identity(bad, verified)
        except ValueError:
            pass
        else:
            raise AssertionError("Invalid metadata was accepted")
    print("PASS 11 identity-policy assertions (synthetic; no device test)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-tools", type=Path, help="Android SDK build-tools version directory")
    parser.add_argument("--old", type=Path, help="Previously distributed APK")
    parser.add_argument("--new", type=Path, help="Exact new signed APK")
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--require-upgrade", action="store_true", help="Exit 2 unless higher-version same-ID same-signer candidate")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return 0
    if not all((args.old, args.new, args.build_tools)):
        parser.error("--old, --new and --build-tools are required")
    try:
        old = inspect_apk(args.old, args.build_tools.resolve(strict=True))
        new = inspect_apk(args.new, args.build_tools.resolve(strict=True))
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        print(json.dumps({"decision": "INSPECTION_FAILED", "error": str(error), "deviceTested": False}, indent=2))
        return 1
    result = {"old": old, "new": new, **compare(old, new)}
    print(json.dumps(result, indent=2))
    return 2 if args.require_upgrade and result["decision"] != "UPGRADE_CANDIDATE" else 0


if __name__ == "__main__":
    sys.exit(main())
