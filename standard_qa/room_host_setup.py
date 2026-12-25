#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""QA-only startup adapter, synthetic metadata. No shipped application modification."""
import argparse,sqlite3,subprocess
from pathlib import Path
PIN="a56b9bbb4b28ead5b69f2faf0040d35f9314982a"
def patch(root,rel,changes):
 p=root/rel
 base=subprocess.check_output(["git","-C",str(root),"show",f"{PIN}:{rel}"])
 if p.read_bytes()!=base:raise ValueError(f"unexpected source {rel}")
 for old,new in changes:
  old,new=old.encode(),new.encode()
  if base.count(old)!=1:raise ValueError(f"anchor {rel}")
  base=base.replace(old,new,1)
 p.write_bytes(base)
def main():
 p=argparse.ArgumentParser();p.add_argument("--client",type=Path,required=True);p.add_argument("--fixture",type=Path,required=True);p.add_argument("--room",type=Path,required=True);a=p.parse_args()
 if subprocess.check_output(["git","-C",str(a.client),"rev-parse","HEAD"],text=True).strip()!=PIN:raise ValueError("pin")
 root=a.room;root.mkdir()
 for d in ("config","script","deck","replay","expansions","pics","textures","sound"): (root/d).mkdir()
 db=sqlite3.connect(root/"cards.cdb")
 db.execute("CREATE TABLE datas(id INTEGER PRIMARY KEY,ot INTEGER,alias INTEGER,setcode INTEGER,type INTEGER,atk INTEGER,def INTEGER,level INTEGER,race INTEGER,attribute INTEGER,category INTEGER)")
 db.execute("CREATE TABLE texts(id INTEGER PRIMARY KEY,name TEXT,desc TEXT,"+",".join(f"str{i} TEXT" for i in range(1,17))+")")
 for line in (a.fixture/"cards.tsv").read_text().splitlines():
  i,alias,setcode,typ,atk,df,level,race,attr,ot=map(int,line.split("\t"))
  assert typ==17 and alias==0 and setcode==0
  db.execute("INSERT INTO datas VALUES(?,?,?,?,?,?,?,?,?,?,?)",(i,ot,alias,setcode,typ,atk,df,level,race,attr,0))
  db.execute("INSERT INTO texts VALUES("+",".join("?" for _ in range(19))+")",(i,f"Synthetic {i}","Host QA Normal-only",*[""]*16))
 db.commit();db.close()
 (root/"config/strings.conf").write_text("!system 1440 Synthetic core message\n")
 (root/"config/configs.json").write_text("{}\n")
 (root/"config/user_configs.json").write_text("{}\n")
 (root/"config/system.conf").write_text("noClientUpdates = 1\ncoreLogOutput = 2\nenablesound = 0\nenablemusic = 0\n")
 for file in a.fixture.glob("*.ydk"): (root/"deck"/file.name).write_bytes(file.read_bytes())
 patch(a.client,"gframe/data_handler.cpp",[("configs = std::make_unique<GameConfig>();","configs = std::make_unique<GameConfig>();\n\t// QA-only native null driver, never present in delivered product.\n\tconfigs->driver_type = irr::video::EDT_NULL;")])
 patch(a.client,"gframe/gframe.cpp",[('#include "game.h"','#include "game.h"\n#include "netserver.h"\n#include <thread>\n#include <chrono>\n#include <cstdlib>'),("\tif (!data->configs->noClientUpdates)",'''\t// QA-only entry: actual original DataHandler, Game core setup, NetServer, GenericDuel.
\tGame host{};
\tygo::mainGame = &host;
\thost.PopulateResourcesDirectories();
\tif(!host.LoadCore()) { std::puts("QA FAIL native core"); return 2; }
\tif(!ygo::NetServer::StartServer(17911)) { std::puts("QA FAIL server start"); return 3; }
\tstd::puts("QA READY actual original NetServer"); std::fflush(stdout);
\tstd::this_thread::sleep_for(std::chrono::seconds(180));
\tstd::_Exit(0);
\tif (!data->configs->noClientUpdates)''')])
if __name__=="__main__":main()
