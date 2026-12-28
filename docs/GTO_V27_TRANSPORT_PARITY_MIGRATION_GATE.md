# Transport migration must preserve actual EDOPro capabilities

28 December 2026. Inspected the locally rebuilt exact ARM64 client SHA-256 `40104f72f9979616df47bd31f07b61dfb6b221b46a742029b180cad5f86681d4` and its retained pinned Android dependency inputs. Headers identify curl 7.71.1-DEV, libgit2 1.0.1, OpenSSL 1.1.1g. Header claims alone do not establish original build provenance. The retained ARM64 static inputs have these measured SHA-256 identities:

| archive | SHA-256 |
|---|---|
| libcurl.a | 2de097b8bf0ca28779c85a7d615305e8c1b06f3add4ab768084085cf165a7817 |
| libssl.a | ec372be54fc0e77f6545a88137b371fa9b4ea26bb0d39d52cffb1c0a3f225409 |
| libcrypto.a | fe67c86eb474fc84c6dd4697355f773b5d825b2dc0675b5bd6ac181d896fb5c8 |
| libgit2.a | 0fe1478bb476e74e219f08073adae4e7cd3aee792ebf8bd268da2da98fa85b36 |
| libssh2.a | cb3367cb3a8c0f8b001886b2ef2cc71aab18ce72c91dba486690d44cd3f52d79 |

The actual libgit2 archive has 30 distinct undefined libssh2 symbol references; the actual built client ELF has 176 symbol-table rows bearing libssh2 names (including multiple symbol tables; not 176 distinct APIs). The linked client also has the actual clone/fetch and curl option symbols. The pinned repository manager accepts configured repository URLs, clones and fetches repositories and sets certificate locations; the server lobby, image/download and updater paths use curl URL, progress, timeout, certificate and error settings. No external repository or server was contacted for this source/ELF inspection.

The prior isolated modern libgit2/curl/OpenSSL candidates are not drop-in production replacements: the isolated libgit2 disables SSH, whereas the existing client actually links SSH support. The curl archive had no observed undefined nghttp2/PSL/libssh2 references in this particular `nm` check; that is not a proof of supported protocol behavior. A complete corresponding-source migration must preserve verified transport capabilities, include notices and source for actual linked dependencies, keep ordinary library security validation enabled, retain certificate verification, and test actual repository clone/fetch, offline data behavior, TLS, image/data retrieval and lobby behavior using authorized fixtures before claiming parity. Do not silently remove SSH from the production client or claim compatibility from link-only witnesses. No code or private resources were changed, no binaries published, and no legal clearance or runtime pass is claimed.
