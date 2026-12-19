// SPDX-License-Identifier: AGPL-3.0-or-later
#include "dmgx_seat_topology.h"
#include <cstdlib>
#include <iostream>
#include <vector>
using dmgx::Seat; using dmgx::SeatTopology; using dmgx::index;
static unsigned checks;
static void check(bool result) { ++checks; if(!result) { std::cerr<<"FAIL case "<<checks<<"\n"; std::exit(1); } }
int main() {
    for(unsigned n=2;n<=4;++n) {
        const SeatTopology t(n);
        check(t.count()==n); check(t.full_mask()==(1u<<n)-1);
        for(unsigned mask=0;mask<=t.full_mask();++mask) {
            unsigned live=0; for(unsigned i=0;i<n;++i) live+=(mask>>i)&1u;
            check(t.active_count(mask)==live);
            for(unsigned p=0;p<n;++p) {
                const auto actor=static_cast<Seat>(p);
                std::vector<unsigned> expected;
                for(unsigned offset=1;offset<n;++offset) {
                    unsigned other=(p+offset)%n;
                    if(mask&(1u<<other)) expected.push_back(other);
                }
                const auto list=t.opponents(actor,mask);
                const bool active=(mask&(1u<<p))!=0;
                check(list.size==(active?expected.size():0));
                if(active) for(unsigned i=0;i<list.size;++i) check(index(list.seats[i])==expected[i]);
                for(unsigned other=0;other<6;++other)
                    check(t.can_target(actor,static_cast<Seat>(other),mask)==(active && other<n && other!=p && (mask&(1u<<other))));
                const auto next=t.next(actor,mask);
                check(next.has_value()==(live>=2));
                if(next) check(index(*next)==expected.front());
                const auto opp=t.legacy_opponent(actor);
                check(opp.has_value()==(n==2));
                if(opp) check(index(*opp)==1-p);
            }
            check(!t.next(static_cast<Seat>(255),mask)); 
            check(!t.can_target(static_cast<Seat>(255),Seat::one,mask));
        }
        check(!t.valid_mask(1u<<n));
        check(!t.next(Seat::one,1u<<n));
        check(t.opponents(Seat::one,1u<<n).size==0);
    }
    for(unsigned n: {0u,1u,5u,255u}) {
        SeatTopology t(n); check(t.count()==0); check(!t.valid_mask(0)); check(!t.next(Seat::one,0));
    }
    std::cout<<"PASS: "<<checks<<" seat topology assertions (2/3/4, all survivor masks, invalid IDs)\n";
}
