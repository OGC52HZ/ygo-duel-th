#!/usr/bin/env python3
"""Private host-only OCGCore 11.0 initialization audit. Not Android or game-effect test."""
import argparse,collections,ctypes as C,hashlib,json,pathlib,re,sqlite3,zipfile,sys
U32=C.c_uint32;U64=C.c_uint64;I32=C.c_int32;U8=C.c_uint8;U16=C.c_uint16;P=C.c_void_p
class Data(C.Structure):
 _fields_=[('code',U32),('alias',U32),('setcodes',C.POINTER(U16)),('type',U32),('level',U32),('attribute',U32),('race',U64),('attack',I32),('defense',I32),('lscale',U32),('rscale',U32),('link_marker',U32)]
Reader=C.CFUNCTYPE(None,P,U32,C.POINTER(Data))
Done=C.CFUNCTYPE(None,P,C.POINTER(Data))
Script=C.CFUNCTYPE(C.c_int,P,P,C.c_char_p)
Log=C.CFUNCTYPE(None,P,C.c_char_p,C.c_int)
class Player(C.Structure):
 _fields_=[('startingLP',U32),('startingDrawCount',U32),('drawCountPerTurn',U32)]
class Options(C.Structure):
 _fields_=[('seed',U64*4),('flags',U64),('team1',Player),('team2',Player),('cardReader',Reader),('payload1',P),('scriptReader',Script),('payload2',P),('logHandler',Log),('payload3',P),('cardReaderDone',Done),('payload4',P),('enableUnsafeLibraries',U8)]
class NewCard(C.Structure):
 _fields_=[('team',U8),('duelist',U8),('code',U32),('con',U8),('loc',U32),('seq',U32),('pos',U32)]
def sha(x):return hashlib.sha256(x).hexdigest()
class Core:
 def __init__(self,path,data,script):
  self.lib=C.CDLL(str(pathlib.Path(path).resolve()))
  l=self.lib
  l.OCG_GetVersion.argtypes=[C.POINTER(C.c_int),C.POINTER(C.c_int)]
  a=C.c_int();b=C.c_int();l.OCG_GetVersion(C.byref(a),C.byref(b));assert (a.value,b.value)==(11,0)
  l.OCG_CreateDuel.argtypes=[C.POINTER(P),C.POINTER(Options)];l.OCG_CreateDuel.restype=C.c_int
  l.OCG_DestroyDuel.argtypes=[P];l.OCG_DestroyDuel.restype=None
  l.OCG_LoadScript.argtypes=[P,C.c_char_p,U32,C.c_char_p];l.OCG_LoadScript.restype=C.c_int
  l.OCG_DuelNewCard.argtypes=[P,C.POINTER(NewCard)];l.OCG_DuelNewCard.restype=None
  l.OCG_DuelQueryCount.argtypes=[P,U8,U32];l.OCG_DuelQueryCount.restype=U32
  self.data=data;self.script=script
  self.keep={}
  for code,row in data.items():
   x=Data();i,ot,alias,setcode,typ,atk,deff,lv,race,atr,cat=row
   x.code=i;x.alias=alias;x.type=typ;x.attack=atk;x.defense=0 if typ&0x4000000 else deff;x.link_marker=deff if typ&0x4000000 else 0
   x.level=-(lv&255) if lv<0 else lv&255;x.lscale=(lv>>24)&255;x.rscale=(lv>>16)&255;x.race=race;x.attribute=atr
   codes=[(setcode>>(16*j))&65535 for j in range(4)];codes=[v for v in codes if v]
   if codes:
    k=(U16*(len(codes)+1))(*codes,0);x.setcodes=C.cast(k,C.POINTER(U16))
   else:k=None
   self.keep[i]=(x,k)
  @Reader
  def reader(_p,code,out):
   self.reads.append(code)
   if code in self.keep:C.memmove(out,C.byref(self.keep[code][0]),C.sizeof(Data))
   else:
    C.memset(out,0,C.sizeof(Data));self.unknown.append(code)
  @Script
  def script_reader(_p,duel,name):
   n=name.decode('utf-8','replace')
   self.requests.append(n)
   if not re.fullmatch(r'[A-Za-z0-9_./-]+',n) or n.startswith('/') or '..' in pathlib.PurePosixPath(n).parts:
    self.blocked.append(n);return 0
   src=self.overrides.get(n,self.script.get(n))
   if src is None:
    self.missing.append(n);return 0
   src=src[3:] if src.startswith(b'\xef\xbb\xbf') else src
   return l.OCG_LoadScript(duel,src,len(src),name)
  @Log
  def log(_p,msg,kind):
   if kind==0:self.errors.append(msg.decode('utf-8','replace') if msg else '')
  self.reader=reader;self.script_reader=script_reader;self.log=log;self.done=Done()
 def one(self,id,overrides=None):
  self.reads=[];self.errors=[];self.missing=[];self.blocked=[];self.requests=[];self.unknown=[];self.overrides=overrides or {}
  l=self.lib; d=P();o=Options((U64*4)(1,2,3,4),0x800|0x2000|0x4000|0x8000|0x20000,Player(8000,5,1),Player(8000,5,1),self.reader,None,self.script_reader,None,self.log,None,self.done,None,0)
  if id not in self.data:return {'id':id,'status':'missing_data'}
  if not self.data[id][4] or self.data[id][4]&0x4000:return {'id':id,'status':'catalog_not_playable'}
  e=l.OCG_CreateDuel(C.byref(d),C.byref(o))
  if e or not d:return {'id':id,'status':'create_failed','result':e}
  try:
   bootstrap=[self.script_reader(None,d,x.encode()) for x in ('constant.lua','utility.lua')]
   if not all(bootstrap):return {'id':id,'status':'bootstrap_failed','errors':self.errors,'missing':self.missing}
   typ=self.data[id][4];loc=0x40 if (typ&(0x40|0x2000|0x800000) or ((typ&0x4000000) and (typ&1))) else 1
   q=NewCard(0,0,id,0,loc,0,8)
   l.OCG_DuelNewCard(d,C.byref(q))
   count=l.OCG_DuelQueryCount(d,0,loc)
   alias=self.data[id][2];expected='c%d.lua'%(alias if alias and 0<abs(alias-id)<10 else id)
   normal=bool(typ&0x10) and not bool(typ&0x1000000)
   missing=[n for n in self.missing if n!='c0.lua' and not(normal and n==expected)]
   status='init_pass' if count==1 and id in self.reads and not self.errors and not missing and not self.blocked and not [i for i in self.unknown if i!=0] else 'init_fail'
   return dict(id=id,status=status,count=count,reads=self.reads,requests=self.requests,errors=self.errors,missing=missing,expected_normal_missing=normal and expected in self.missing,blocked=self.blocked,unknown=[i for i in self.unknown if i!=0])
  finally:l.OCG_DestroyDuel(d)
def load(base,delta):
 data={};paths={};delta_paths={}
 for file,prefix,db_prefix in [(base,'assets/defaults/script/','assets/defaults/expansions/'),(delta,'script/','expansions/')]:
  with zipfile.ZipFile(file) as z:
   for n in z.namelist():
    if n.startswith(db_prefix) and n.endswith('.cdb'):
     c=sqlite3.connect(':memory:');c.deserialize(z.read(n))
     for row in c.execute('select * from datas'):
      assert row[0] not in data,row[0];data[row[0]]=row
     c.close()
    if n.startswith(prefix) and n.endswith('.lua'):
     path=n[len(prefix):];src=z.read(n);paths[path]=src
     if prefix=='script/':delta_paths[path]=src
 by=collections.defaultdict(list)
 for n in paths:by[n.split('/')[-1]].append(n)
 scripts=dict(paths)
 delta_by=collections.defaultdict(list)
 for path in delta_paths:delta_by[path.rsplit('/',1)[-1]].append(path)
 ambiguous=[]
 for n,pp in by.items():
  if delta_by[n]:
   if len({delta_paths[p] for p in delta_by[n]})==1:scripts[n]=delta_paths[delta_by[n][0]]
   else:ambiguous.append(n)
  elif n in paths:scripts[n]=paths[n]
  elif len({paths[p] for p in pp})==1:scripts[n]=paths[pp[0]]
  elif len(pp)==1:scripts[n]=paths[pp[0]]
  else:ambiguous.append(n)
 return data,scripts,ambiguous
def main():
 p=argparse.ArgumentParser()
 for a in ('core','base','delta','ids','out'):p.add_argument('--'+a,required=True)
 p.add_argument('--user');p.add_argument('--limit',type=int);p.add_argument('--profile',choices=['candidate-script','coherent','helper-only','coherent-catalog'],default='candidate-script');p.add_argument('--candidate-only',action='store_true')
 a=p.parse_args();ids=json.loads(pathlib.Path(a.ids).read_text())
 if a.limit:ids=ids[:a.limit]
 data,scripts,amb=load(a.base,a.delta);print('cards',len(data),'ambiguous script names',amb,flush=True)
 core=Core(a.core,data,scripts)
 u=zipfile.ZipFile(a.user) if a.user else None
 changed={};helpers={}
 if u:
  for n in u.namelist():
   if n.startswith('EDOPro/repositories/delta-bagooska/script/') and n.endswith('.lua') and not re.search(r'/c\d+\.lua$',n):
    f=n.rsplit('/',1)[1]
    if f in helpers and helpers[f]!=u.read(n):raise ValueError('ambiguous user helper '+f)
    helpers[f]=u.read(n)
   if n.startswith('EDOPro/repositories/delta-bagooska/script/') and re.search(r'/c\d+\.lua$',n):
    f=n.rsplit('/',1)[1]
    if f in changed and changed[f]!=u.read(n):raise ValueError('ambiguous user script '+f)
    changed[f]=u.read(n)
 full_overlay={**helpers,**changed}
 res=[]
 for i in ids:
  old=core.one(i) if not a.candidate_only else {'id':i,'status':'not_run'}
  row={'id':i,'baseline':old}
  if u:
   alias=data[i][2];f='c%d.lua'%(alias if alias and 0<abs(alias-i)<10 else i)
   if a.profile=='helper-only':row['candidate']=core.one(i,helpers)
   elif a.profile=='coherent-catalog':row['candidate']=core.one(i,full_overlay)
   elif f in changed:row['candidate']=core.one(i,({**helpers,f:changed[f]} if a.profile=='coherent' else {f:changed[f]}))
   else:row['candidate']={'id':i,'status':'missing_candidate_script'}
  res.append(row)
  if len(res)%50==0:print('tested',len(res),flush=True)
  # incremental private output to preserve evidence if native process exits
  if len(res)%20==0:pathlib.Path(a.out).write_text(json.dumps({'rows':res,'complete':False},ensure_ascii=False))
 summary={'base':dict(collections.Counter(r['baseline']['status'] for r in res)),'candidate':dict(collections.Counter(r.get('candidate',{}).get('status') for r in res)),'ambiguous_script_names':amb,'profile':a.profile,'helper_count':len(helpers) if a.profile!='candidate-script' else 0,'runtime_scope':'Linux host only: OCG_CreateDuel, bootstrap, OCG_DuelNewCard, query count; no actual effect activation, no Android.'}
 pathlib.Path(a.out).write_text(json.dumps({'summary':summary,'rows':res,'complete':True},ensure_ascii=False,indent=2))
 print(summary)
if __name__=='__main__':main()
