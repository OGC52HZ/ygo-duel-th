#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Fail-closed GTO final-package preflight. Evidence must be independently reviewed, not synthesized."""
import argparse,hashlib,io,json,pathlib,re,sqlite3,subprocess,sys,zipfile
REQUIRED_ANDROID=tuple(f"android_api_{i}" for i in range(28,37))
REQUIRED_GAME=(
 "startup_storage_repair","thai_menu","thai_card_database","native_core_api","card_effect_registration","real_effect_gameplay",
 "master_rule_1_5","goat_speed_rush","extra_rules","single_match_side","tag_relay","ffa_3_4",
 "deck_editor_search","ydk_import_export","test_hand","local_ai","lan_duel","internet_duel",
 "replay_saved_played","spectator","thai_voice_audio","classic_neon_solar","image_permission_fallback",
 "single_apk_offline_resources","physical_arm64_install_and_play","release_signature","no_known_blocking_defects"
)
REQUIRED=set(REQUIRED_ANDROID)|set(REQUIRED_GAME)
DEVICE_ENVIRONMENTS={"physical_arm64","native_arm64_emulator","translated_arm64_emulator"}
RUNTIME_ENVIRONMENTS=DEVICE_ENVIRONMENTS|{"local_host"}
STATIC_CASES={"thai_card_database","release_signature","no_known_blocking_defects"}
REQUIRED_NATIVE_COMPONENTS={
 "libEDOProClient.so","libassetcopier.so","libdmgx_ffa.so","libdmgx_wb_bridge.so",
 "libe_sqlite3.so","libocgcore.so","libopenal.so","libwindbotaot.so"
}
REQUIRED_COPY_FILES={
 "config/system.conf","config/strings.conf","config/languages/Thai/strings.conf",
 "config/languages/Thai/cardsTH.cdb","expansions/cards.cdb","script/constant.lua",
 "script/utility.lua","script/cards_specific_functions.lua","script/proc_normal.lua"
}
def require(ok,message):
 if not ok: raise ValueError(message)
def validate_ledger(ledger,digest):
 require(ledger.get("schema")==1 and ledger.get("apk_sha256")==digest,"test evidence does not cover exact APK")
 require(ledger.get("review_state")=="approved","independent test review incomplete")
 require(ledger.get("known_blocking_defects")==[],"known blocking defects remain")
 require(isinstance(ledger.get("release_signer_sha256"),str) and re.fullmatch("[0-9a-f]{64}",ledger["release_signer_sha256"]),"approved release signer absent")
 cases=ledger.get("cases")
 require(isinstance(cases,dict) and set(cases)==REQUIRED,"required test set incomplete or unexpected")
 for key,record in cases.items():
  require(isinstance(record,dict) and record.get("result")=="pass" and record.get("apk_sha256")==digest,key+" not confirmed on exact package")
  require(isinstance(record.get("evidence_ref"),str) and record["evidence_ref"].strip(),key+" missing evidence")
  kind=record.get("environment")
  require(kind in RUNTIME_ENVIRONMENTS|{"reviewed_static"},"unrecognized evidence environment")
  if key in REQUIRED_ANDROID:
   require(kind in DEVICE_ENVIRONMENTS and record.get("api")==int(key.rsplit("_",1)[1]),key+" Android runtime evidence absent")
  elif key=="physical_arm64_install_and_play":
   require(kind=="physical_arm64","physical installation/gameplay unverified")
  elif key in {"native_core_api","card_effect_registration"}:
   require(kind in RUNTIME_ENVIRONMENTS,key+" actual runtime evidence absent")
  elif key not in STATIC_CASES:
   require(kind in DEVICE_ENVIRONMENTS,key+" device behavior not verified")
 return True
def validate_native_abi(badging):
 lines=re.findall(r"(?m)^native-code:.*$",badging)
 require(len(lines)==1 and re.fullmatch(r"native-code:\s*'arm64-v8a'\s*",lines[0]),"APK must contain only ARM64 native code")
def validate_native_components(archive):
 prefix="lib/arm64-v8a/"
 libs=[n for n in archive.namelist() if n.startswith("lib/") and n.endswith(".so")]
 require(bool(libs) and all(n.startswith(prefix) and "/" not in n[len(prefix):] for n in libs),"non-ARM64 or misplaced native libraries")
 for name in REQUIRED_NATIVE_COMPONENTS:
  path=prefix+name
  require(path in libs and archive.getinfo(path).file_size>0,"missing or empty required native component: "+name)
def validate_resource_manifest(archive):
 names=set(archive.namelist())
 for name in ("assets/index.txt","assets/filelist.txt","assets/update/config/strings.conf","assets/update/config/languages/Thai/strings.conf"):
  require(name in names and archive.getinfo(name).file_size>0,"missing or empty packaged resource anchor: "+name)
 dirs=archive.read("assets/index.txt").decode("utf-8").splitlines()
 rows=archive.read("assets/filelist.txt").decode("utf-8").splitlines()
 require(len(dirs)==len(set(dirs)) and len(rows)==len(set(rows)),"duplicate AssetCopy declarations")
 require({"config","script","expansions","config/languages/Thai"}<=set(dirs)<=set(rows),"required AssetCopy directories absent")
 declared=set(rows)-set(dirs)
 prefix="assets/defaults/"
 actual={n[len(prefix):] for n in names if n.startswith(prefix) and not n.endswith("/")}
 require(declared==actual,"AssetCopy file list and packaged defaults differ")
 require(REQUIRED_COPY_FILES<=declared,"required startup, database, script or Thai resource missing")
 require(all(archive.getinfo(prefix+n).file_size>0 for n in REQUIRED_COPY_FILES),"required packaged resource empty")
 thai="config/languages/Thai/strings.conf"
 require(archive.read(prefix+thai)==archive.read("assets/update/"+thai),"Thai menu default/update variants disagree")
def validate_locale_variants(archive):
 cols=["id","name","desc"]+[f"str{i}" for i in range(1,17)]
 rowsets=[]
 for variant in ("defaults","update"):
  name=f"assets/{variant}/config/languages/Thai/cardsTH.cdb"
  require(name in archive.namelist(),"missing Thai DB variant")
  with sqlite3.connect(":memory:") as db:
   db.deserialize(archive.read(name))
   require(db.execute("pragma integrity_check").fetchone()==("ok",),"Thai DB invalid")
   rows=db.execute("SELECT "+",".join(cols)+" FROM texts ORDER BY id").fetchall()
   require(len(rows)==25217,"Thai DB count mismatch")
   require(len({r[0] for r in rows})==25217 and all(isinstance(r[0],int) and r[0]>0 for r in rows),"Thai DB duplicate or invalid card ID")
   require(all(isinstance(r[1],str) and r[1].strip() for r in rows),"Thai DB missing English-name slot")
   rowsets.append(rows)
 require(rowsets[0]==rowsets[1],"Thai DB variants disagree on card IDs, names or effects/prompts")
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("apk",type=pathlib.Path);p.add_argument("rights",type=pathlib.Path);p.add_argument("tests",type=pathlib.Path);p.add_argument("--aapt",required=True);p.add_argument("--apksigner",required=True);a=p.parse_args()
 try:
  require(a.apk.name=="GTO_DUEL_V27_THAI_FULL_ARM64.apk","unexpected final filename")
  digest=hashlib.file_digest(a.apk.open("rb"),"sha256").hexdigest()
  reviewed=json.loads(a.tests.read_text());validate_ledger(reviewed,digest)
  subprocess.run([sys.executable,str(pathlib.Path(__file__).with_name("check_release_rights_ledger.py")),str(a.apk),str(a.rights)],check=True)
  certs=subprocess.check_output([a.apksigner,"verify","--verbose","--print-certs",str(a.apk)],text=True)
  cert_hashes=re.findall(r"Signer #\d+ certificate SHA-256 digest:\s*([0-9a-fA-F]{64})",certs)
  require(len(cert_hashes)==1 and cert_hashes[0].lower()==reviewed["release_signer_sha256"],"release signer mismatch")
  txt=subprocess.check_output([a.aapt,"dump","badging",str(a.apk)],text=True)
  require("application-label:'GTO DUEL'" in txt and "package: name='io.github.ogc52hz.dmgxduel'" in txt,"GTO package/display mismatch")
  require("sdkVersion:'28'" in txt and "targetSdkVersion:'36'" in txt,"Android SDK mismatch")
  validate_native_abi(txt)
  require("application-debuggable" not in txt,"debuggable package cannot be final release")
  require(not any(k in txt for k in ("android.permission.MANAGE_EXTERNAL_STORAGE","android.permission.WRITE_EXTERNAL_STORAGE","android.permission.READ_EXTERNAL_STORAGE")),"broad storage permission present")
  with zipfile.ZipFile(a.apk) as z:
   require(z.testzip() is None and len(z.namelist())==len(set(z.namelist())),"APK CRC/duplicates")
   validate_native_components(z)
   validate_resource_manifest(z)
   validate_locale_variants(z)
  print("PASS release preflight: exact package, evidence and reviewed rights ledger. No guarantee of undiscovered bugs.")
 except (ValueError,KeyError,OSError,subprocess.CalledProcessError,zipfile.BadZipFile,sqlite3.Error) as e:
  raise SystemExit("HOLD RELEASE: "+str(e))
if __name__=="__main__":main()

