#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pinned BufferIO explicit UTF16 code-unit traits for modern libc++."""
import argparse,hashlib,subprocess
from pathlib import Path

PIN="a56b9bbb4b28ead5b69f2faf0040d35f9314982a"
OLD_SHA="2883c5e50879ea3ca0eb5cf0e90b76863ef5a686d24fcda7c86d048f8e3d10b4"
NEW_SHA="d0ffb08cc4246b59c036d65b9d8c32d50080d5548987ed739a2b6172b3f16565"
OLD=b'#include "text_types.h"\n\nclass BufferIO {'
NEW=b'#include "text_types.h"\n#include <cwchar>\n#include <ios>\n\n// libc++ no longer supplies generic char_traits for uint16_t. Keep the\n// original wire/replay UTF-16 numeric code-unit type and provide explicit\n// traits in our own namespace, without specializing std for a built-in type.\nnamespace epro {\nstruct utf16_codeunit_traits {\n    using char_type = uint16_t;\n    using int_type = uint32_t;\n    using off_type = std::streamoff;\n    using pos_type = std::streampos;\n    using state_type = std::mbstate_t;\n    static constexpr void assign(char_type& a, const char_type& b) noexcept { a=b; }\n    static constexpr bool eq(char_type a, char_type b) noexcept { return a==b; }\n    static constexpr bool lt(char_type a, char_type b) noexcept { return a<b; }\n    static constexpr int compare(const char_type* a, const char_type* b, size_t n) noexcept {\n        for(size_t i=0;i<n;++i) {\n            if(lt(a[i],b[i])) return -1;\n            if(lt(b[i],a[i])) return 1;\n        }\n        return 0;\n    }\n    static constexpr size_t length(const char_type* p) noexcept {\n        size_t n=0; while(p[n]!=0) ++n; return n;\n    }\n    static constexpr const char_type* find(const char_type* p, size_t n, const char_type& c) noexcept {\n        for(size_t i=0;i<n;++i) if(eq(p[i],c)) return p+i;\n        return nullptr;\n    }\n    static char_type* move(char_type* dst,const char_type* src,size_t n) noexcept {\n        if(n) std::memmove(dst,src,n*sizeof(char_type)); return dst;\n    }\n    static char_type* copy(char_type* dst,const char_type* src,size_t n) noexcept {\n        if(n) std::memcpy(dst,src,n*sizeof(char_type)); return dst;\n    }\n    static char_type* assign(char_type* dst,size_t n,char_type c) noexcept {\n        if(n) std::fill_n(dst,n,c); return dst;\n    }\n    static constexpr int_type to_int_type(char_type c) noexcept { return c; }\n    static constexpr char_type to_char_type(int_type c) noexcept { return static_cast<char_type>(c); }\n    static constexpr bool eq_int_type(int_type a,int_type b) noexcept { return a==b; }\n    static constexpr int_type eof() noexcept { return UINT32_MAX; }\n    static constexpr int_type not_eof(int_type c) noexcept { return eq_int_type(c,eof())?0:c; }\n};\nusing utf16_codeunit_view = std::basic_string_view<uint16_t,utf16_codeunit_traits>;\n}\n\nclass BufferIO {'
OLD_DECL=b'DecodeUTF16(epro::basic_string_view<uint16_t> source'
NEW_DECL=b'DecodeUTF16(epro::utf16_codeunit_view source'

def patch_file(path):
    raw=path.read_bytes()
    digest=hashlib.sha256(raw).hexdigest()
    if digest==NEW_SHA:
        print("Pinned explicit UTF16 traits already applied",digest);return
    if digest!=OLD_SHA or raw.count(OLD)!=1 or raw.count(OLD_DECL)!=1:
        raise ValueError("Unexpected pinned BufferIO SHA or anchor")
    raw=raw.replace(OLD,NEW,1).replace(OLD_DECL,NEW_DECL,1)
    if hashlib.sha256(raw).hexdigest()!=NEW_SHA:
        raise ValueError("Unexpected patched BufferIO SHA")
    path.write_bytes(raw)
    print("Pinned explicit UTF16 traits",NEW_SHA)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("checkout",nargs="?",type=Path)
    p.add_argument("--test-copy",type=Path)
    a=p.parse_args()
    if (a.checkout is None)==(a.test_copy is None):p.error("Specify exactly one checkout or test copy")
    if a.test_copy:
        patch_file(a.test_copy);return
    root=a.checkout.resolve()
    if (root/"deps/edopro/gframe/bufferio.h").is_file():root=root/"deps/edopro"
    if subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True).strip()!=PIN:
        raise ValueError("Pinned client revision mismatch")
    patch_file(root/"gframe/bufferio.h")
if __name__=="__main__":main()
