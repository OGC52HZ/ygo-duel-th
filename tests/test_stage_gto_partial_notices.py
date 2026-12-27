#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
import hashlib, importlib.util, json, pathlib, tempfile, unittest, zipfile
P=pathlib.Path
spec=importlib.util.spec_from_file_location("notice_stage",P(__file__).parents[1]/"tools/stage_gto_partial_notices.py")
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class Notices(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.d=P(self.tmp.name)
        self.root=self.d/"root";self.rev="a"*40
        self.file=self.root/"owner/repo"/self.rev/"LICENSE"
        self.file.parent.mkdir(parents=True)
        self.b=b"Authored artificial notice for test only.\n";self.file.write_bytes(self.b)
        self.row={"repository":"owner/repo","revision":self.rev,"path":"LICENSE",
                  "git_blob_sha1":hashlib.sha1(b"blob "+str(len(self.b)).encode()+b"\0"+self.b).hexdigest(),
                  "sha256":hashlib.sha256(self.b).hexdigest()}
        self.index=self.d/"index.json";self.maven=self.d/"maven.json"
        self.maven.write_text(json.dumps({"status":"PUBLIC_MAVEN_METADATA_ONLY_NOT_RELEASE_CLEARANCE","rows":[{"coordinate":"test:dummy:1"}]}))
    def tearDown(self):self.tmp.cleanup()
    def idx(self,rows):self.index.write_text(json.dumps({"entries":rows}))
    def test_deterministic(self):
        self.idx([self.row]);a=self.d/"a.zip";b=self.d/"b.zip"
        r=m.stage(self.index,self.root,self.maven,a);q=m.stage(self.index,self.root,self.maven,b)
        self.assertEqual(r,q);self.assertEqual(a.read_bytes(),b.read_bytes())
        with zipfile.ZipFile(a) as z:self.assertEqual(z.read("public-source-notices/owner/repo/"+self.rev+"/LICENSE"),self.b)
        self.assertRaises(FileExistsError,m.stage,self.index,self.root,self.maven,a)
    def test_refuse_wrong_hash(self):
        self.idx([self.row]);self.file.write_bytes(b"changed")
        with self.assertRaises(ValueError):m.stage(self.index,self.root,self.maven,self.d/"bad.zip")
        self.assertFalse((self.d/"bad.zip").exists())
    def test_refuse_duplicates_and_invalid_paths(self):
        for rows in ([self.row,self.row],[{**self.row,"path":"../LICENSE"}],[{**self.row,"repository":"../repo"}]):
            with self.subTest(rows=rows):
                self.idx(rows)
                with self.assertRaises((ValueError,FileNotFoundError)):m.stage(self.index,self.root,self.maven,self.d/"bad.zip")
                self.assertFalse((self.d/"bad.zip").exists())
if __name__=="__main__":unittest.main()
