#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pure synthetic filesystem tests for source staging. Not library/client QA."""
import hashlib
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

P=Path(__file__).resolve().parents[1]/"tools"/"patch_ftevent_source_wiring.py"
spec=importlib.util.spec_from_file_location("wiring",P)
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

class Wiring(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.up=self.root/"android"
        self.ft=self.root/"ft";self.event=self.root/"event";self.c=self.root/"candidate"
        self.cl={}
        self.deps=[]
        for name,group,_,_ in m.DEPS:
            old=self.up/"deps"/group/"lib"/"arm64-v8a"/name
            new=self.c/"static"/name
            self.write(old,b"legacy:"+name.encode())
            self.write(new,b"new:"+name.encode())
            legacy=hashlib.sha1(old.read_bytes()).hexdigest()
            self.deps.append((name,group,legacy,m.sha(new)))
            self.cl[old]=legacy
        for group in ("freetype","libevent"):
            self.write(self.up/"deps"/group/"Android.mk",(m.EXPORT_OLD+"\n").encode())
        self.write(self.ft/"include/ft2build.h",b"FT")
        self.write(self.ft/"include/freetype/freetype.h",b"FT header")
        self.write(self.ft/"include/freetype/config/ftconfig.h",b"source header")
        self.write(self.c/"ft-build/include/freetype/config/ftconfig.h",b"generated FT ABI")
        self.write(self.event/"include/event2/event.h",b"event")
        self.write(self.event/"include/event2/thread.h",b"thread")
        self.write(self.c/"event-build/include/event2/event-config.h",b"generated event ABI")
    def tearDown(self):
        self.tmp.cleanup()
    @staticmethod
    def write(p,b):
        p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
    def fake_git(self,root,*cmd):
        if cmd==("rev-parse","HEAD"):
            return {self.up:m.ANDROID,self.ft:m.FT,self.event:m.EVENT}[root]
        if cmd==("diff","--name-only") or cmd==("diff","--cached","--name-only"):
            return ""
        if cmd[0]=="hash-object":
            return self.cl[Path(cmd[1])]
        raise AssertionError(cmd)
    def launch(self):
        with patch.object(m,"DEPS",self.deps),patch.object(m,"git",self.fake_git),patch.object(sys,"argv",["patch",str(self.up),str(self.ft),str(self.event),str(self.c)]):
            m.main()
    def test_valid_and_generated_precedence(self):
        self.launch()
        for name,group,_,digest in self.deps:
            self.assertEqual(m.sha(self.up/"deps"/group/"lib/arm64-v8a"/name),digest)
            self.assertIn(m.EXPORT_NEW,(self.up/"deps"/group/"Android.mk").read_text())
        self.assertEqual((self.up/"deps/freetype/source-candidate/include/freetype/config/ftconfig.h").read_bytes(),b"generated FT ABI")
        self.assertEqual((self.up/"deps/libevent/source-candidate/include/event2/event-config.h").read_bytes(),b"generated event ABI")
    def unchanged(self):
        for name,group,_,_ in self.deps:
            self.assertEqual((self.up/"deps"/group/"lib/arm64-v8a"/name).read_bytes(),b"legacy:"+name.encode())
            self.assertNotIn(m.EXPORT_NEW,(self.up/"deps"/group/"Android.mk").read_text())
            self.assertFalse((self.up/"deps"/group/"source-candidate").exists())
    def test_reject_bad_hash_before_any_change(self):
        (self.c/"static/libevent_core.a").write_bytes(b"bad")
        with self.assertRaises(ValueError):
            self.launch()
        self.unchanged()
    def test_reject_missing_header_before_any_change(self):
        (self.c/"event-build/include/event2/event-config.h").unlink()
        with self.assertRaises(ValueError):
            self.launch()
        self.unchanged()
    def test_reject_unexpected_original_blob(self):
        self.cl[self.up/"deps/libevent/lib/arm64-v8a/libevent_core.a"]="wrong"
        with self.assertRaises(ValueError):
            self.launch()
        self.unchanged()
    def test_reject_mk_anchor_before_any_change(self):
        (self.up/"deps/libevent/Android.mk").write_text("changed anchor")
        with self.assertRaises(ValueError):
            self.launch()
        self.unchanged()
if __name__=="__main__":
    unittest.main()
