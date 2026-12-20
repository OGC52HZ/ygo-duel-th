// SPDX-License-Identifier: AGPL-3.0-or-later
package io.github.edo9300.edopro.ffa;
import java.util.*;
import java.nio.charset.StandardCharsets;
public final class FfaBridgeTest {
    private static void check(boolean b,String m){if(!b)throw new AssertionError(m);}
    private static final NativeFfa.Source SOURCE=new NativeFfa.Source(){
        public long[] readCard(int id){return new long[]{0,0,17,1000,1000,4,1,1};}
        public byte[] readScript(String n){
            // The core constructs a zero-code placeholder before its libraries are loaded.
            if(n.equals("c0.lua")) return null;
            String body;
            if(n.equals("constant.lua")) body="DMGX_FIXTURE_CONSTANT=1";
            else if(n.equals("utility.lua")) body="assert(DMGX_FIXTURE_CONSTANT==1); aux={}; function GetID() return self_table,self_code end";
            else if(n.matches("c[0-9]+[.]lua")) body="local s,id=GetID(); assert(s and id); function s.initial_effect(c) end";
            else return null;
            return body.getBytes(StandardCharsets.UTF_8);
        }
    };
    private static void run(int n){
        int[][] main=new int[n][40],extra=new int[n][0];
        for(int i=0;i<n;i++)for(int j=0;j<40;j++)main[i][j]=100000001+i*100+j;
        long h=NativeFfa.create(SOURCE,n,new long[]{1,2,3,4},main,extra);
        try {
            int[] s=NativeFfa.snapshot(h,0);check(s[0]==n&&s[4]==(1<<n)-1,"FFA seats");
            for(int p=0;p<n;p++){check(s[11+6*p]==8000,"separate LP");check(s[13+6*p]>=5,"hand count");}
            for(int p=0;p<n;p++){
                int[] state=NativeFfa.snapshot(h,p);int offset=11+n*6;int c=state[offset++];
                for(int i=0;i<c;i++,offset+=8){
                    int owner=state[offset],loc=state[offset+1],code=state[offset+4];
                    check(loc!=2||owner==p,"opponents hand IDs never present");
                    if(loc==2)check(code>=100000001+p*100&&code<100000041+p*100,"own hand ID");
                }
            }
            int seat=s[7];check(seat==0,"initial turn seat");
            check(NativeFfa.prompt(h,1).length==0,"unauthorized prompt hidden");
            byte[] prompt=NativeFfa.prompt(h,seat);check(prompt.length>2,"real prompt");
            FfaPrompt p=FfaPrompt.parse(prompt,s[10]);check(p.kind==11,"initial main phase");
            int summon=-1;for(int i=0;i<p.choices.size();i++)if(p.choices.get(i).label.equals("อัญเชิญปกติ")){summon=i;break;}
            check(summon!=-1,"normal summon choice");
            boolean rejected=false;try{NativeFfa.respond(h,1,s[6],p.response(List.of(summon)));}catch(IllegalStateException e){rejected=true;}check(rejected,"wrong seat rejected");
            NativeFfa.respond(h,seat,s[6],p.response(List.of(summon)));
            int[] after=NativeFfa.snapshot(h,0);check(after[6]>s[6],"sequence advanced");
            rejected=false;try{NativeFfa.respond(h,seat,s[6],new byte[4]);}catch(IllegalStateException e){rejected=true;}check(rejected,"stale response rejected");
            int current=after[7];FfaPrompt next=FfaPrompt.parse(NativeFfa.prompt(h,current),after[10]);
            for(int i=0;i<4*n+8&&next.kind!=11;i++){
                if(next.kind==18||next.kind==19||next.kind==16){
                    int idx=0;
                    if(next.kind==16){
                        idx=-1;
                        for(int k=0;k<next.choices.size();k++)if(next.choices.get(k).value==-1)idx=k;
                        check(idx>=0,"optional chain prompt");
                    }
                    NativeFfa.respond(h,current,after[6],next.response(List.of(idx)));
                }else throw new AssertionError("unexpected fixture prompt "+next.kind);
                after=NativeFfa.snapshot(h,0);current=after[7];next=FfaPrompt.parse(NativeFfa.prompt(h,current),after[10]);
            }
            check(next.kind==11,"normal summon must return to main command, got "+next.kind+" at seat "+next.seat+" "+Arrays.toString(Arrays.copyOf(after,11)));
            int off=11+6*n;int cnt=after[off++];boolean field=false;
            for(int i=0;i<cnt;i++,off+=8)if(after[off]==0&&after[off+1]==4&&after[off+3]==1&&after[off+4]>0)field=true;
            check(field,"real normal summon appears on field");
            int end=-1;
            for(int i=0;i<next.choices.size();i++)if(next.choices.get(i).value==7&&next.choices.get(i).label.equals("End Phase")){end=i;break;}
            check(end>=0,"end phase choice available: "+next.choices.stream().map(c->c.label+"="+c.value).toList()+" "+Arrays.toString(Arrays.copyOf(after,11)));
            NativeFfa.respond(h,current,after[6],next.response(List.of(end)));
            // The engine can ask other seats to respond during the end phase.
            // Only decline optional chains in this deterministic all-normal-monster fixture.
            int[] turn=NativeFfa.snapshot(h,1);
            for(int i=0;i<2*n+4 && turn[1]!=1;i++){
                check(turn[9]==0&&turn[7]>=0,"awaiting valid prompt: "+Arrays.toString(Arrays.copyOf(turn,11)));
                FfaPrompt pending=FfaPrompt.parse(NativeFfa.prompt(h,turn[7]),turn[10]);
                int skip=-1;
                for(int k=0;k<pending.choices.size();k++)if(pending.kind==16&&pending.choices.get(k).value==-1)skip=k;
                check(skip>=0,"unexpected end-turn prompt: "+pending.kind+" seat "+pending.seat+" phase "+turn[2]);
                NativeFfa.respond(h,turn[7],turn[6],pending.response(List.of(skip)));
                turn=NativeFfa.snapshot(h,1);
            }
            check(turn[1]==1,"turn passes to next seat: "+Arrays.toString(Arrays.copyOf(turn,11)));
            System.out.println("PASS JNI "+n+" seats: safe per-viewer card visibility, response routing, summon, placement, turn pass");
        } finally {NativeFfa.close(h);}
    }
    public static void main(String[] args){run(3);run(4);}
}
