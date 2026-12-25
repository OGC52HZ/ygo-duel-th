#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
import argparse,hashlib,subprocess
from pathlib import Path
PIN="a56b9bbb4b28ead5b69f2faf0040d35f9314982a"
def blob(client,path):return subprocess.check_output(["git","-C",str(client),"show",f"{PIN}:{path}"]).decode("utf-8")
def main():
 p=argparse.ArgumentParser();p.add_argument("--client",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
 if subprocess.check_output(["git","-C",str(a.client),"rev-parse","HEAD"],text=True).strip()!=PIN:raise ValueError("client pin mismatch")
 a.out.mkdir(parents=True,exist_ok=True)
 net=blob(a.client,"gframe/netserver.cpp")
 start=net.index("void NetServer::ServerEchoRead(");end=net.index("\nvoid NetServer::ServerEchoEvent(",start)
 fn=net[start:end];assert "evbuffer_copyout" in fn and "HandleCTOSPacket" in fn
 (a.out/"server_echo_read.inc").write_text("// Exact pinned original receive/framing callback.\n"+fn+"\n")
 start=net.index("if((pktType != CTOS_SURRENDER) && (pktType != CTOS_CHAT)")
 end=net.index("\n\tswitch(pktType)",start)
 gate=net[start:end];assert gate.count("return;")==1
 (a.out/"server_state_gate.inc").write_text("// Exact original predicate; return adapted only for test helper.\n"+gate.replace("return;","return false;")+"\nreturn true;\n")
 duel=blob(a.client,"gframe/generic_duel.cpp")
 start=duel.index("case MSG_DRAW: {",duel.index("void GenericDuel::Sending("))
 end=duel.index("\n\tcase ",start+1);section=duel[start:end]
 loopstart=section.index("for(uint32_t i = 0; i < count; ++i)")
 loopend=section.index("\n\t\tSEND(nullptr);",loopstart)
 loop=section[loopstart:loopend]
 (a.out/"draw_mask.inc").write_text("// Exact pinned original draw privacy loop.\n"+loop+"\n")
 for label,v in (("netserver",net),("generic_duel",duel),("callback",fn),("state predicate",gate),("draw mask",loop)):print(label,hashlib.sha256(v.encode()).hexdigest())
if __name__=="__main__":main()
