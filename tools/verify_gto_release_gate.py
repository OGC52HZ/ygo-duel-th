#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Fail-closed GTO final-package preflight. Evidence must be independently reviewed, not synthesized."""
import argparse,hashlib,io,json,pathlib,re,sqlite3,struct,subprocess,sys,zipfile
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
def validate_package_display(badging):
 labels=[line for line in badging.splitlines() if line.startswith("application-label:")]
 packages=[line for line in badging.splitlines() if line.startswith("package:")]
 require(labels==["application-label:'GTO DUEL V27'"],"GTO V27 display label mismatch")
 require(len(packages)==1 and re.match(r"^package: name='io\.github\.ogc52hz\.dmgxduel'(?:\s|$)",packages[0]),"GTO package identity mismatch")
def validate_native_abi(badging):
 lines=re.findall(r"(?m)^native-code:.*$",badging)
 require(len(lines)==1 and re.fullmatch(r"native-code:\s*'arm64-v8a'\s*",lines[0]),"APK must contain only ARM64 native code")
def validate_elf64_arm64(data,name):
 require(len(data)>=64 and data[:7]==b"\x7fELF\x02\x01\x01","invalid ELF64 LE header: "+name)
 elf_type,machine,version=struct.unpack_from("<HHI",data,16)
 require((elf_type,machine,version)==(3,183,1),"not AArch64 shared ELF: "+name)
 offset=struct.unpack_from("<Q",data,32)[0]
 hdr_size,entry_size,count=struct.unpack_from("<HHH",data,52)
 require(hdr_size==64 and entry_size==56 and count>0 and offset>=64 and offset+entry_size*count<=len(data),"invalid ELF program headers: "+name)
 ph=[struct.unpack_from("<IIQQQQQQ",data,offset+entry_size*i) for i in range(count)]
 loads=[r for r in ph if r[0]==1]
 require(loads and any(r[1]&1 and r[5]>0 for r in loads),"no executable PT_LOAD: "+name)
 for _,_,file_offset,vaddr,_,filesz,memsz,align in loads:
  require(align>=16384 and align&(align-1)==0 and file_offset%align==vaddr%align,"native ELF LOAD not 16KiB compatible: "+name)
  require(filesz<=memsz and file_offset+filesz<=len(data),"invalid native ELF LOAD bounds: "+name)
 relro=[r for r in ph if r[0]==0x6474e552]
 require(relro and all((r[3]+r[6])%16384==0 and r[6]>0 for r in relro),"native ELF RELRO not 16KiB compatible: "+name)
def validate_native_components(archive):
 prefix="lib/arm64-v8a/"
 libs=[n for n in archive.namelist() if n.startswith("lib/") and n.endswith(".so")]
 require(bool(libs) and all(n.startswith(prefix) and "/" not in n[len(prefix):] for n in libs),"non-ARM64 or misplaced native libraries")
 require({prefix+n for n in REQUIRED_NATIVE_COMPONENTS}<=set(libs),"required native component missing")
 for path in libs:
  validate_elf64_arm64(archive.read(path),path)
def validate_relative_path(name):
 require(bool(name) and not name.startswith("/") and "\\" not in name and all(p not in ("",".","..") for p in name.split("/")),"noncanonical AssetCopy path")
def validate_resource_manifest(archive):
 names=set(archive.namelist())
 variants=(("defaults","index.txt","filelist.txt"),("update","indexu.txt","filelistu.txt"))
 for variant,index,filelist in variants:
  prefix="assets/"+variant+"/"
  for anchor in ("assets/"+index,"assets/"+filelist):
   require(anchor in names and archive.getinfo(anchor).file_size>0,"missing or empty resource manifest: "+anchor)
  dirs=archive.read("assets/"+index).decode("utf-8").splitlines()
  rows=archive.read("assets/"+filelist).decode("utf-8").splitlines()
  require(len(dirs)==len(set(dirs)) and len(rows)==len(set(rows)),"duplicate AssetCopy declarations")
  required_dirs={"config","config/languages","config/languages/Thai"}
  if variant=="defaults":required_dirs|={"script","expansions"}
  require(required_dirs<=set(dirs)<=set(rows),"required AssetCopy directories absent: "+variant)
  declared=set(rows)-set(dirs)
  actual={n[len(prefix):] for n in names if n.startswith(prefix) and not n.endswith("/")}
  require(declared==actual and not actual&set(dirs),"AssetCopy file list and packaged resources differ: "+variant)
  dirset=set(dirs)
  for n in set(rows):
   validate_relative_path(n)
   parts=n.split("/")
   require(all("/".join(parts[:i]) in dirset for i in range(1,len(parts))),"AssetCopy parent directory undeclared: "+variant)
  required=REQUIRED_COPY_FILES if variant=="defaults" else {"config/strings.conf","config/languages/Thai/strings.conf","config/languages/Thai/cardsTH.cdb"}
  require(required<=declared,"required startup, database, script or Thai resource missing: "+variant)
  require(all(archive.getinfo(prefix+n).file_size>0 for n in required),"required packaged resource empty: "+variant)
 thai="config/languages/Thai/strings.conf"
 require(archive.read("assets/defaults/"+thai)==archive.read("assets/update/"+thai),"Thai menu default/update variants disagree")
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
  validate_package_display(txt)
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

