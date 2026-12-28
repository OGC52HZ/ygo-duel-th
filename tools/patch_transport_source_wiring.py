#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Wire reviewed source-built transport candidates into a disposable Android checkout.
This is an opt-in QA candidate. It must never be described as a release or proof
of transport runtime parity. The pinned original checkout and repo main stay intact.
"""
from __future__ import annotations
import argparse, hashlib, pathlib, re, shutil, subprocess

LEGACY = {
    "curl/lib/arm64-v8a/libcurl.a": "2de097b8bf0ca28779c85a7d615305e8c1b06f3add4ab768084085cf165a7817",
    "openssl/lib/arm64-v8a/libssl.a": "ec372be54fc0e77f6545a88137b371fa9b4ea26bb0d39d52cffb1c0a3f225409",
    "openssl/lib/arm64-v8a/libcrypto.a": "fe67c86eb474fc84c6dd4697355f773b5d825b2dc0675b5bd6ac181d896fb5c8",
    "libgit2/lib/arm64-v8a/libgit2.a": "0fe1478bb476e74e219f08073adae4e7cd3aee792ebf8bd268da2da98fa85b36",
    "libgit2/lib/arm64-v8a/libssh2.a": "cb3367cb3a8c0f8b001886b2ef2cc71aab18ce72c91dba486690d44cd3f52d79",
}
REPO_SOURCE_SHA = "508930cec80d09552d96305f987b6467b6fec072f6c71a8fc729a0b57f57886b"

def digest(p: pathlib.Path) -> str:
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def require(test: bool, message: str) -> None:
    if not test:
        raise SystemExit(message)

def hardened_source(original: str) -> str:
    # Remove only the pinned override so libgit2 retains its own standard
    # repository ownership validation. Do not weaken certificate validation.
    pat = (r"^#if \(LIBGIT2_VER_MAJOR>0 && LIBGIT2_VER_MINOR>=3\) \|\| LIBGIT2_VER_MAJOR>1\n"
           r"(?:(?!^#endif\n)[\s\S])*?^#endif\n")
    matches = list(re.finditer(pat, original, flags=re.M))
    require(len(matches) == 1, "Unexpected repository validation guard")
    block = matches[0].group()
    require("OPT_SET_OWNER_VALIDATION" in block, "Unexpected repository validation text")
    updated = original[:matches[0].start()] + original[matches[0].end():]
    require("OPT_SET_OWNER_VALIDATION" not in updated, "Validation override remains")
    require("GIT_OPT_SET_SSL_CERT_LOCATIONS" in updated, "Certificate configuration disappeared")
    return updated

def check_archives(paths: dict[str, pathlib.Path], readelf: pathlib.Path) -> None:
    for dest, p in paths.items():
        require(p.is_file() and p.stat().st_size > 8, f"Missing candidate {dest}")
        output = subprocess.check_output([str(readelf), "-h", str(p)], text=True)
        machines = re.findall(r"Machine:\s+([^\n]+)", output)
        require(bool(machines) and all("AArch64" in x for x in machines), f"Non-ARM64 archive {dest}")
        print(f"Candidate {dest} SHA256={digest(p)} objects={len(machines)}")

def check_version(p: pathlib.Path, pattern: str) -> None:
    require(p.is_file() and bool(re.search(pattern, p.read_text(), re.M)), f"Unexpected version: {p.name}")

def main() -> None:
    parser = argparse.ArgumentParser()
    for name in ("upstream", "curl", "openssl", "ssh", "git", "llvm"):
        parser.add_argument(f"--{name}", required=True, type=pathlib.Path)
    a = parser.parse_args()
    root = a.upstream.resolve()
    require(subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip() == "36517642ce8151d9e6e5fb1acb801dfa7a8ef1f5", "Wrong Android checkout")
    require(subprocess.check_output(["git", "-C", str(root / "deps/edopro"), "rev-parse", "HEAD"], text=True).strip() == "a56b9bbb4b28ead5b69f2faf0040d35f9314982a", "Wrong client checkout")
    deps = root / "deps"
    for rel, sha in LEGACY.items():
        require(digest(deps / rel) == sha, f"Unexpected original archive {rel}")
    repo = deps / "edopro/gframe/repo_manager.cpp"
    require(digest(repo) == REPO_SOURCE_SHA, "Unexpected original repository manager")
    updated = hardened_source(repo.read_text())
    sources = {
        "curl/lib/arm64-v8a/libcurl.a": a.curl / "lib/libcurl.a",
        "openssl/lib/arm64-v8a/libssl.a": a.openssl / "lib/libssl.a",
        "openssl/lib/arm64-v8a/libcrypto.a": a.openssl / "lib/libcrypto.a",
        "libgit2/lib/arm64-v8a/libgit2.a": a.git / "lib/libgit2.a",
        "libgit2/lib/arm64-v8a/libssh2.a": a.ssh / "lib/libssh2.a",
    }
    check_archives(sources, a.llvm / "llvm-readelf")
    check_version(a.curl / "include/curl/curlver.h", r'^#define LIBCURL_VERSION\s+"8\.24\.0"')
    for name, value in (("MAJOR", 3), ("MINOR", 5), ("PATCH", 10)):
        check_version(a.openssl / "include/openssl/opensslv.h", rf"^#\s*define OPENSSL_VERSION_{name}\s+{value}\b")
    check_version(a.git / "include/git2/version.h", r'^#define LIBGIT2_VERSION\s+"1\.9\.8"')
    check_version(a.ssh / "include/libssh2.h", r'^#define LIBSSH2_VERSION\s+"1\.11\.1"')
    require((a.git / "include/git2.h").is_file(), "Missing git2.h")
    for dep, prefix in (("curl", a.curl), ("openssl", a.openssl), ("libgit2", a.git)):
        require((prefix / "include").is_dir() and (deps / dep / "include").is_dir(), "Missing include directory")

    # Only the disposable pinned checkout is altered. Validate all inputs first.
    for rel, src in sources.items():
        shutil.copy2(src, deps / rel)
        require(digest(src) == digest(deps / rel), f"Copy mismatch: {rel}")
    for dep, prefix in (("curl", a.curl), ("openssl", a.openssl), ("libgit2", a.git)):
        target = deps / dep / "include"
        shutil.rmtree(target)
        shutil.copytree(prefix / "include", target)
    for name in ("libssh2.h", "libssh2_sftp.h", "libssh2_publickey.h"):
        shutil.copy2(a.ssh / "include" / name, deps / "libgit2/include" / name)
    repo.write_text(updated)
    print("PASS candidate archives and matching headers wired, standard ownership validation retained")
    print("NOT runtime, NOT full client integration, NOT release")

if __name__ == "__main__":
    main()
