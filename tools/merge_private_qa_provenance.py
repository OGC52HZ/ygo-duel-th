#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Merge QA source evidence without granting rights, publishing data, or signing APK."""
import argparse,collections,hashlib,json
from pathlib import Path
import zipfile

MANIFESTS={'assets/index.txt','assets/indexu.txt','assets/filelist.txt','assets/filelistu.txt'}
VARIANTS=('defaults','update')
EXPECTED_VOICE={'turn_mine.wav','opponent_turn.wav','phase_dp.wav','phase_sp.wav','phase_m1.wav',
                'phase_bp.wav','phase_m2.wav','phase_ep.wav','voice_win.wav','voice_lose.wav'}

def filehash(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def digest(b):return hashlib.sha256(b).hexdigest()

def main():
    if not __debug__:raise SystemExit('Validation must remain enabled')
    p=argparse.ArgumentParser()
    for k in ('data-ledger','data','combined','lineage','voice-map','out'):
        p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args()
    assert 'PENDING' in a.out.name and not a.out.exists()
    old=json.loads(a.data_ledger.read_text()); lin=json.loads(a.lineage.read_text())
    voices=json.loads(a.voice_map.read_text())
    assert old['summary']['approved_entries']==0 and lin['summary']['approved_for_distribution']==0
    hdata=filehash(a.data); hcombined=filehash(a.combined)
    assert old['summary']['stage_sha256']==hdata
    assert lin['summary']['actual_stage_checked_sha256']==hdata
    voice_by_name={v['event']:v for v in voices}
    assert len(voices)==len(voice_by_name)==10 and set(voice_by_name)==EXPECTED_VOICE
    new_voice={'assets/'+variant+'/sound/'+name for variant in VARIANTS for name in EXPECTED_VOICE}
    entries=old['entries']; script_count=0; missing_count=0; count=collections.Counter()
    with zipfile.ZipFile(a.data) as d,zipfile.ZipFile(a.combined) as c:
        assert d.testzip() is None and c.testzip() is None
        assert len(d.namelist())==len(set(d.namelist())) and len(c.namelist())==len(set(c.namelist()))
        assert set(d.namelist())==set(entries)
        assert set(c.namelist())==set(entries)|new_voice
        lua={n for n,r in entries.items() if r['category']=='lua_script'}
        assert lua==set(lin['entries'])
        for n,r in entries.items():
            assert r['review']=='pending' and r['rights']=='unverified'
            data=d.read(n); combined=c.read(n)
            assert digest(data)==r['sha256']
            if n in MANIFESTS:
                r['previous_data_stage_sha256']=r['sha256']
                r['sha256']=digest(combined);r['bytes']=len(combined)
                r['candidate_evidence']=['Regenerated AssetCopy manifest for private QA data+voice stage']
            else:
                assert combined==data
            if n in lua:
                proof=lin['entries'][n]
                assert proof['sha256']==r['sha256']
                evidence=proof['source_lineage'];r['exact_source_lineage']=evidence
                r['candidate_evidence']=['Exact pinned CardScripts Git blob/basename lineage; source license obligations and rights pending'] if evidence else ['No exact upstream lineage match; review required']
                if evidence:script_count+=1
                else:missing_count+=1
            count[r['category']]+=1
        for n in sorted(new_voice):
            name=n.rsplit('/',1)[-1];m=voice_by_name[name];b=c.read(n)
            assert digest(b)==m['sha256'] and len(b)==m['bytes']
            entries[n]={'sha256':m['sha256'],'bytes':len(b),'category':'user_source_speech_candidate',
                'source_kind':'private_voice_candidate','source_member':m['source'],
                'candidate_evidence':['User-supplied source context and local candidate speech mapping; actual playback and redistribution not cleared'],
                'review':'pending','rights':'unverified','distribution_permission':'not-reviewed'}
            count['user_source_speech_candidate']+=1
    assert script_count==lin['summary']['matched_occurrences'] and missing_count==lin['summary']['unmatched_occurrences']
    s={'state':'PRIVATE_QA_DATA_VOICE_PENDING_NOT_APK_NOT_RELEASE','data_stage_sha256':hdata,
       'combined_stage_sha256':hcombined,'previous_ledger_sha256':filehash(a.data_ledger),
       'script_lineage_sha256':filehash(a.lineage),'voice_map_sha256':filehash(a.voice_map),
       'entries_total':len(entries),'approved_entries':0,'unverified_entries':len(entries),
       'category_counts':dict(sorted(count.items())),'script_exact_lineage_occurrences':script_count,
       'script_unmatched_occurrences':missing_count,'voice_candidate_occurrences':len(new_voice)}
    a.out.write_text(json.dumps({'inventory_schema':2,'summary':s,'entries':entries},sort_keys=True,separators=(',',':'))+'\n')
    print(json.dumps(dict(s,ledger_sha256=filehash(a.out)),sort_keys=True,indent=2))
if __name__=='__main__':main()
