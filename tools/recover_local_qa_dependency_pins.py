"""Recover the exact previously independently rebuilt *local QA* dependencies.
Historical CI tool files are retained. Only disposable copies get the exact
recorded local hashes; any content mismatch refuses to continue.
"""
import ast,json,hashlib,os
from pathlib import Path

p=Path.cwd()
tmp=Path(os.environ['RUNNER_TEMP'])
record=json.loads(Path(os.environ['GTO_LOCAL_LOCK']).read_text())
assert record['status']=='LOCAL_QA_NOT_RELEASE_NOT_DEVICE_TEST'
lock={x['name']:x for x in record['dependencies']}
assert len(lock)==12

def sha(x):
 with x.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def deps(x):
 for n in ast.parse(x.read_text()).body:
  if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='DEPS' for t in n.targets):
   return ast.literal_eval(n.value)
 raise AssertionError('DEPS not found')
def checked(name,source,historical):
 r=lock[name]
 assert r['reference_sha256']==historical and r['verification'] in ('exact-historical-reference','new-local-independent-repeat-not-historical-runtime')
 assert source.is_file() and sha(source)==r['actual_sha256'] and source.stat().st_size==r['bytes'],name
 return r['actual_sha256']
def copy_with(old,new,pairs):
 assert not new.exists()
 s=old.read_text()
 for a,b in pairs:
  assert len(a)==len(b)==64 and s.count(a)==1
  s=s.replace(a,b,1)
 new.write_text(s)
 return new

def phase_sfaudio():
 old='43c7b0b0a13c1be4ce5b976fc6a55029849324e90fdac01e1d2694c4487342e8'
 new=checked('deps/sfAudio/lib/arm64-v8a/libopenal.so',tmp/'openal-qa/pkg/lib/arm64-v8a/libopenal.so',old)
 q=p/'qa/sfaudio_android/build.sh';copy_with(q,q.with_name('build-local-QA-only.sh'),[(old,new)])
def phase_source():
 q=p/'tools/patch_source_dependency_wiring.py';pairs=[]
 for group,rel,dest,legacy,h in deps(q):
  root={'audio':'sfaudio-qa','irr':'irr-qa','sqlite':'sqlite-qa'}[group]
  pairs.append((h,checked(dest,tmp/root/rel,h)))
 copy_with(q,q.with_name('patch_source_dependency_wiring_LOCAL_QA.py'),pairs)
def phase_ft():
 q=p/'tools/patch_ftevent_source_wiring.py';pairs=[]
 for name,group,legacy,h in deps(q):
  pairs.append((h,checked(group+'/'+name,tmp/'ftevent-qa/static'/name,h)))
 copy_with(q,q.with_name('patch_ftevent_source_wiring_LOCAL_QA.py'),pairs)
def phase_modern():
 q=p/'tools/build_modern_aot_base.sh'
 old='43c7b0b0a13c1be4ce5b976fc6a55029849324e90fdac01e1d2694c4487342e8'
 new=checked('deps/sfAudio/lib/arm64-v8a/libopenal.so',p/'upstream/libs/arm64-v8a/libopenal.so',old)
 out=copy_with(q,q.with_name('build_modern_aot_base_LOCAL_QA.sh'),[(old,new)])
 s=out.read_text()
 anchor='test "$selected_sdk" = 10.0.405'
 assert s.count(anchor)==1
 # The official SDK CLI task configuration runs the identical ILLink task
 # assembly in-process. No tasks, checks, or trimming are skipped.
 insert=anchor+'''\npython3 "$GTO_LOCAL_TASK_CONFIG" "$windbot/net8/WindBotAndroidAot.csproj"\n'''
 s=s.replace(anchor,insert)
 anchor='mkdir -p "$root/qa-evidence"\nif ! (cd "$upstream" && ./gradlew assembleDebug'
 assert s.count(anchor)==1
 s=s.replace(anchor,'''mkdir -p "$root/qa-evidence"
printf '\\ndistributionSha256Sum=17f277867f6914d61b1aa02efab1ba7bb439ad652ca485cd8ca6842fccec6e43\\n' >> "$upstream/gradle/wrapper/gradle-wrapper.properties"
if ! (cd "$upstream" && ./gradlew assembleDebug''',1)
 out.write_text(s)
if __name__=='__main__':
 import sys
 {'sfaudio':phase_sfaudio,'source':phase_source,'ftevent':phase_ft,'modern':phase_modern}[sys.argv[1]]()
 print('PASS exact preverified local dependency identity',sys.argv[1])
