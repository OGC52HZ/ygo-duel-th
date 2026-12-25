#include "dmgx_voice_routing.h"
#include <cassert>
#include <iostream>
using namespace ygo::dmgx_voice;
int main() {
    unsigned checks=0;
    auto chk=[&](bool ok){++checks; assert(ok);};
    chk(HasPerspective(false,false,0,1,1));
    chk(HasPerspective(false,false,1,1,1));
    chk(HasPerspective(false,true,0,0,0));
    chk(!HasPerspective(true,false,0,1,1));
    chk(!HasPerspective(false,false,7,1,1));
    chk(!HasPerspective(false,false,0,2,2));
    chk(!HasPerspective(false,false,0,1,2));
    chk(Turn(true,0)==Event::TurnMine);
    chk(Turn(true,1)==Event::TurnOpponent);
    chk(Turn(false,0)==Event::GenericTurn);
    chk(Turn(false,1)==Event::GenericTurn);
    chk(Turn(true,255)==Event::GenericTurn);
    chk(Phase(1,true,0)==Event::Draw);
    chk(Phase(2,true,0)==Event::Standby);
    chk(Phase(4,true,0)==Event::Main1);
    chk(Phase(8,true,0)==Event::Battle);
    chk(Phase(0x100,true,0)==Event::Main2);
    chk(Phase(0x200,true,0)==Event::End);
    chk(Phase(0x200,true,1)==Event::GenericPhase);
    chk(Phase(0x200,false,0)==Event::GenericPhase);
    chk(Phase(0x200,true,255)==Event::GenericPhase);
    for (unsigned p : {0x10,0x20,0x40,0x80,0x0,0xffff})
        chk(Phase(p,true,0)==Event::GenericPhase);
    chk(Result(true,0,false,false)==Event::Win);
    chk(Result(true,1,false,false)==Event::Lose);
    chk(Result(true,2,false,false)==Event::None);
    chk(Result(true,255,false,false)==Event::None);
    chk(Result(false,0,false,false)==Event::None);
    chk(Result(true,0,true,false)==Event::None);
    chk(Result(true,1,false,true)==Event::None);
    std::cout << checks << " voice routing assertions passed\n";
}
