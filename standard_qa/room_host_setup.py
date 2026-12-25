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
 patch(a.client,"gframe/gframe.cpp",[('#include "game.h"','#include "game.h"\n#include "netserver.h"\n#include "game_config.h"\n#include "data_manager.h"\n#include "deck_manager.h"\n#include "replay.h"\n#include <thread>\n#include <chrono>\n#include <cstdio>\n#include <cstdlib>'),("\tshow_changelog = args[LAUNCH_PARAM::CHANGELOG].enabled;",'''	// QA-only bootstrap; original DataManager/DeckManager/Game::SetupDuel/NetServer/GenericDuel, no graphical device.
	std::setvbuf(stdout,nullptr,_IONBF,0);
	std::setvbuf(stderr,nullptr,_IONBF,0);
	ygo::GameConfig config{};
	ygo::gGameConfig = &config;
	config.coreLogOutput = ygo::CORE_LOG_TO_FILE;
	std::puts("QA stage config");
	ygo::DataManager card_data{};
	ygo::gDataManager = &card_data;
	if(!card_data.LoadStrings(EPRO_TEXT("./config/strings.conf")) || !card_data.LoadDB(EPRO_TEXT("./cards.cdb"))) {
		std::puts("QA FAIL synthetic DB"); return 2;
	}
	std::puts("QA stage DataManager");
	ygo::DeckManager decks{};
	ygo::gdeckManager = &decks;
	decks.LoadLFList();
	ygo::DeckManager::SetDeckFolder(EPRO_TEXT("./deck/"));
	ygo::Replay::SetReplayFolder(EPRO_TEXT("./replay/"));
	std::puts("QA stage DeckManager");
	Game host{};
	ygo::mainGame = &host;
	host.PopulateResourcesDirectories();
	host.ocgcore = Core::Load(ygo::Utils::GetWorkingDirectory());
	if(!host.ocgcore) { std::puts("QA FAIL native core"); return 2; }
	std::puts("QA stage native core");
	if(!ygo::NetServer::StartServer(17911)) { std::puts("QA FAIL server start"); return 3; }
	std::puts("QA READY actual original NetServer"); std::fflush(stdout);
	std::this_thread::sleep_for(std::chrono::seconds(180));
	std::_Exit(0);
'''+ "\tshow_changelog = args[LAUNCH_PARAM::CHANGELOG].enabled;")])
if __name__=="__main__":main()
