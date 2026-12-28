#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Synthetic manifest-only tests, not an Android game or rights review."""
import json, sys, tempfile, unittest, zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from complete_private_qa_layout import ROOT_DIRS, INDEX, FILELIST, complete, run, sha, filehash

class LayoutTests(unittest.TestCase):
    def test_missing_empty_roots_and_collision_controls(self):
        missing,index,listing=complete(['config'],['config','config/system.conf'],{'config/system.conf'})
        self.assertEqual(missing,ROOT_DIRS-{'config'})
        self.assertEqual(set(index.decode().splitlines()),ROOT_DIRS)
        self.assertEqual(set(listing.decode().splitlines()),ROOT_DIRS|{'config/system.conf'})
        for args in [
            (['config','config'],['config','config/system.conf'],{'config/system.conf'}),
            (['config'],['config','config/system.conf','extra'],{'config/system.conf'}),
            (['config'],['config','replay'],{'replay'}),
            (['config'],['config'],{'config'}),
        ]:
            with self.subTest(args=args),self.assertRaises(AssertionError): complete(*args)

    def test_archive_and_rights_ledger_preservation(self):
        with tempfile.TemporaryDirectory() as temp:
            d=Path(temp); stage=d/'fixture.zip'; ledger=d/'fixture.json'
            members={INDEX:b'config\n',FILELIST:b'config\nconfig/system.conf\n',
                     'assets/defaults/config/system.conf':b'authored synthetic payload'}
            with zipfile.ZipFile(stage,'x') as z:
                for n,b in members.items():z.writestr(n,b)
            entries={n:{'sha256':sha(b),'bytes':len(b),'review':'pending','rights':'unverified'} for n,b in members.items()}
            summary={'combined_stage_sha256':filehash(stage),
                     'state':'PRIVATE_QA_DATA_VOICE_PENDING_NOT_APK_NOT_RELEASE',
                     'approved_entries':0,'entries_total':3,'unverified_entries':3}
            ledger.write_text(json.dumps({'inventory_schema':2,'summary':summary,'entries':entries}))
            out=d/'GTO_PRIVATE_QA_LAYOUT.zip'; out_ledger=d/'LAYOUT_PENDING.json'
            run(stage,ledger,out,out_ledger,filehash(stage),filehash(ledger))
            with zipfile.ZipFile(out) as z:
                self.assertEqual(z.read('assets/defaults/config/system.conf'),members['assets/defaults/config/system.conf'])
                self.assertEqual(set(z.namelist()),set(members))
                self.assertEqual(set(z.read(INDEX).decode().splitlines()),ROOT_DIRS)
            result=json.loads(out_ledger.read_text())
            self.assertEqual(result['summary']['approved_entries'],0)
            self.assertEqual(result['summary']['combined_stage_sha256'],filehash(out))
            self.assertEqual(filehash(stage),summary['combined_stage_sha256'])
            bad=d/'bad.json'; summary['approved_entries']=1
            bad.write_text(json.dumps({'inventory_schema':2,'summary':summary,'entries':entries}))
            with self.assertRaises(AssertionError):
                run(stage,bad,d/'GTO_PRIVATE_QA_BAD.zip',d/'BAD_PENDING.json',filehash(stage),filehash(bad))
            self.assertFalse((d/'GTO_PRIVATE_QA_BAD.zip').exists())
if __name__=='__main__':unittest.main()
