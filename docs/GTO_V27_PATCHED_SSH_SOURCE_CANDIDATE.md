# Patched SSH source candidate: isolated, not production

28 December 2026. The upstream [libssh2 site](https://libssh2.org/) still identifies upstream 1.11.1 as the published stable release. The [Debian source tracker](https://security-tracker.debian.org/tracker/source-package/libssh2) lists its maintained package 1.11.1-6 and resolved issues; this is a candidate route to retain the original Android client's actual linked SSH support without relying on the unidentified historical archive. Debian's [accepted source announcement](https://tracker.debian.org/news/1786973/accepted-libssh2-1111-6-source-into-unstable/) independently supplies the following recorded source file SHA-256 identities, all four of which matched local HTTPS downloads:

| Source file | SHA-256 |
|---|---|
| libssh2_1.11.1-6.dsc | 74a21ac2c6fd1ad234f8c9f7313649ceb7edd3e9ea8e35bcec9aa71f04e44d23 |
| libssh2_1.11.1.orig.tar.gz | d9ec76cbe34db98eec3539fe2c899d26b0c837cb3eb466a56b0f109cabf658f7 |
| libssh2_1.11.1.orig.tar.gz.asc | f5618c9356a1d5a8059d6cf64015d86547f06b2b8b1f542fbbaf381a736c8075 |
| libssh2_1.11.1-6.debian.tar.xz | 458237338c295ff7679bc76b00a82ae2c2501e647d107166f9e3fafbb6dd388a |

Standard dpkg-source extraction applied all ten packaged patches. The environment could not independently validate the inline PGP signature, so only exact source-file digest matching against the Debian published announcement is claimed. The extracted source notices show BSD3 and ISC terms; COPYING SHA-256 f7f9633cf9ff2f1333f3d7ce46973a8716a4d2a2815ad56f30d437d5fea7bafe and debian/copyright SHA-256 fb5d6b7a53710b6ba04e412a016d222a3e56b9d6e1a2572a8ffc2eae05e6acfb.

**Actual bounded host result:** GCC Debian 14.2.0 and OpenSSL 3.5.10 built the extracted patched source into an x86-64 static archive. A small ordinary offline initialization/version/shutdown witness was linked and **executed**, exit 0 and reported 1.11.1. Host archive SHA-256 a3f25b124b2c99ff8e537b662f1f62f523e2535be7675b55688d0f6dfb68087c; witness SHA-256 12a1d932087fb7baca4de826d7bb5e0f3eac9ba92513e5127696e9292a6d4856. Not Android or live SSH evidence.

Source-only candidate script commit df4c1070995692e925fd4c1b60884c2bfa5f4f36 and workflow commit 2226f2f9b7c8b3f5be9c59b842d21708afbf2d01 started [run 52296976464](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/52296976464) for isolated Android API28 ARM64 static compilation/link with SSH enabled, using the existing pinned OpenSSL and libgit2 sources. The workflow is pending at this checkpoint, not a pass. No original game assets, private QA data, APK, binary or patch text posted to this repository. No network runtime, client integration, rights clearance or final release claimed.
