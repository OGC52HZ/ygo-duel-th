/* SPDX-License-Identifier: AGPL-3.0-or-later
 * Standalone Android transport regression, only synthetic local fixtures.
 * Does not exercise EDOPro UI or third-party servers.
 */
#include <curl/curl.h>
#include <git2.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>

static void check_git(int rc, const char *what) {
    if (rc < 0) {
        const git_error *err = git_error_last();
        fprintf(stderr, "%s: %s\n", what, err ? err->message : "unknown");
        exit(1);
    }
}
static void verify_ref(git_repository *repo, const char *ref, const char *expected) {
    git_oid found, want;
    check_git(git_oid_fromstr(&want, expected), "parse expected OID");
    check_git(git_reference_name_to_id(&found, repo, ref), "resolve ref");
    if (!git_oid_equal(&found, &want)) { fprintf(stderr, "unexpected ref %s\n", ref); exit(1); }
    printf("PASS %s = %s\n", ref, expected);
}
struct payload { char data[128]; size_t len; };
static size_t receive(char *ptr, size_t size, size_t count, void *arg) {
    struct payload *p = arg;
    size_t n = size * count;
    if (n >= sizeof(p->data) - p->len) return 0;
    memcpy(p->data + p->len, ptr, n); p->len += n; p->data[p->len] = 0;
    return n;
}
static void http_get(const char *url, const char *ca) {
    struct payload p = {{0}, 0}; long status = 0;
    CURL *c = curl_easy_init(); if (!c) exit(1);
#define OPT(key, val) do { if (curl_easy_setopt(c, key, val) != CURLE_OK) exit(1); } while (0)
    OPT(CURLOPT_URL, url); OPT(CURLOPT_WRITEFUNCTION, receive); OPT(CURLOPT_WRITEDATA, &p);
    OPT(CURLOPT_CONNECTTIMEOUT, 8L); OPT(CURLOPT_TIMEOUT, 15L);
    OPT(CURLOPT_SSL_VERIFYPEER, 1L); OPT(CURLOPT_SSL_VERIFYHOST, 2L);
    OPT(CURLOPT_NOPROXY, "*");
    if (ca) OPT(CURLOPT_CAINFO, ca);
    CURLcode e = curl_easy_perform(c);
    curl_easy_getinfo(c, CURLINFO_RESPONSE_CODE, &status);
    if (e != CURLE_OK || status != 200 || strcmp(p.data, "GTO_SYNTHETIC_TRANSPORT_OK\n")) {
        fprintf(stderr, "fixture request failed: %s status=%ld bytes=%zu\n", curl_easy_strerror(e), status, p.len);
        exit(1);
    }
    printf("PASS verified fixture response, status=200 bytes=%zu\n", p.len);
    curl_easy_cleanup(c);
#undef OPT
}
int main(int argc, char **argv) {
    if (argc < 2) return 2;
    if (git_libgit2_init() < 0 || curl_global_init(CURL_GLOBAL_DEFAULT) != CURLE_OK) return 1;
    const curl_version_info_data *v = curl_version_info(CURLVERSION_NOW);
    if (!v || strcmp(v->version, "8.24.0") || !(v->features & CURL_VERSION_SSL)) return 1;
    int major, minor, patch; git_libgit2_version(&major, &minor, &patch);
    if (major != 1 || minor != 9 || patch != 8 ||
        !(git_libgit2_features() & GIT_FEATURE_HTTPS) ||
        !(git_libgit2_features() & GIT_FEATURE_SSH)) return 1;
    printf("curl=%s TLS=%s libgit2=%d.%d.%d HTTPS/SSH features enabled\n", v->version, v->ssl_version, major, minor, patch);
    if (argc == 5 && !strcmp(argv[1], "clone")) {
        git_repository *repo = NULL;
        check_git(git_clone(&repo, argv[2], argv[3], NULL), "clone synthetic repository");
        verify_ref(repo, "refs/heads/main", argv[4]);
        git_repository_free(repo);
    } else if (argc == 4 && !strcmp(argv[1], "fetch")) {
        git_repository *repo = NULL; git_remote *remote = NULL;
        check_git(git_repository_open(&repo, argv[2]), "open synthetic clone");
        check_git(git_remote_lookup(&remote, repo, "origin"), "lookup origin");
        check_git(git_remote_fetch(remote, NULL, NULL, NULL), "fetch synthetic repository");
        verify_ref(repo, "refs/remotes/origin/main", argv[3]);
        git_remote_free(remote); git_repository_free(repo);
    } else if (argc == 3 && !strcmp(argv[1], "http")) {
        http_get("http://127.0.0.1:18080/payload", NULL);
        http_get("https://127.0.0.1:18443/payload", argv[2]);
    } else return 2;
    curl_global_cleanup(); git_libgit2_shutdown();
    return 0;
}
