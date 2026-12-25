import json, pathlib, sqlite3, tempfile, unittest, zipfile
from types import SimpleNamespace
from reconcile_private_texts import run

def cdb(records):
 c=sqlite3.connect(':memory:')
 c.execute('create table datas (id integer primary key,ot integer,alias integer,setcode integer,type integer,atk integer,def integer,level integer,race integer,attribute integer,category integer)')
 c.execute('create table texts (id integer primary key,name text,desc text,'+','.join('str%d text'%i for i in range(1,17))+')')
 for i,alias,typ,atk,desc in records:
  c.execute('insert into datas values (?,?,?,?,?,?,?,?,?,?,?)',(i,3,alias,0,typ,atk,100,4,1,1,0))
  c.execute('insert into texts values ('+','.join(['?']*19)+')',(i,'Synthetic '+str(i),desc,*['']*16))
 c.commit()
 return c.serialize()
class Alignment(unittest.TestCase):
 def test_fail_closed(self):
  with tempfile.TemporaryDirectory() as td:
   p=pathlib.Path(td)
   base_records=[(101,0,33,100,'old'),(202,203,33,100,'old'),(303,0,17,100,'old'),(404,0,33,100,'old'),(505,0,33,100,'old'),(606,0,33,100,'old')]
   new=[(i,a,t,atk if i!=505 else 200,'new') for i,a,t,atk,_ in base_records]
   with zipfile.ZipFile(p/'base.zip','w') as z:
    z.writestr('assets/defaults/expansions/cards.cdb',cdb(base_records))
    for i in (101,203,404,505):z.writestr('assets/defaults/script/official/c%d.lua'%i,'-- same synthetic')
   with zipfile.ZipFile(p/'user.zip','w') as z:
    z.writestr('EDOPro/expansions/cards.cdb',cdb(new))
    for i in (101,203,404,505):z.writestr('EDOPro/script/official/c%d.lua'%i,'-- changed synthetic' if i==404 else '-- same synthetic')
   (p/'reference.cdb').write_bytes(cdb([(i,a,t,100,d) for i,a,t,_,d in new]))
   (p/'allow.json').write_text(json.dumps([i[0] for i in base_records]))
   run(SimpleNamespace(base=p/'base.zip',user=p/'user.zip',reference=p/'reference.cdb',candidates=p/'allow.json',out=p/'out.zip',report=p/'report.json'))
   report=json.loads((p/'report.json').read_text())
   self.assertEqual(report['summary']['statuses'],{'aligned_text_only':3,'defer_direct_script_version':1,'defer_no_exact_source':1,'defer_script_missing':1})
   with zipfile.ZipFile(p/'out.zip') as z:
    c=sqlite3.connect(':memory:');c.deserialize(z.read('assets/defaults/expansions/cards.cdb'))
    self.assertEqual(c.execute('select id,desc from texts order by id').fetchall(),[(101,'new'),(202,'new'),(303,'new'),(404,'old'),(505,'old'),(606,'old')])
    self.assertEqual(c.execute('select distinct atk from datas').fetchall(),[(100,)])
if __name__=='__main__':unittest.main()
