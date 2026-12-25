// SPDX-License-Identifier: AGPL-3.0-or-later
package io.github.edo9300.edopro.ffa;
import java.nio.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
public final class FfaPromptTest {
    static void check(boolean x,String msg){if(!x)throw new AssertionError(msg);}
    static void reject(Runnable r){try{r.run();throw new AssertionError("invalid selection accepted");}catch(IllegalArgumentException expected){}}
    static ByteBuffer buf(){return ByteBuffer.allocate(1024).order(ByteOrder.LITTLE_ENDIAN);}
    static byte[] bytes(ByteBuffer b){return Arrays.copyOf(b.array(),b.position());}
    static void sumCard(ByteBuffer b,int id,int value){b.putInt(id).put((byte)0).put((byte)2).putInt(id%10).putInt(1).putInt(value);}
    static void counterCard(ByteBuffer b,int id,int amount){b.putInt(id).put((byte)0).put((byte)4).put((byte)(id%10)).putShort((short)amount);}
    static void wire(){
        ByteBuffer b=buf().put((byte)22).put((byte)0).putShort((short)0x1001).putShort((short)4).putInt(2);
        counterCard(b,100001,3);counterCard(b,100002,3);var counter=FfaPrompt.parse(bytes(b),-1);
        check(Arrays.equals(counter.response(List.of(2,2)),new byte[]{2,0,2,0}),"counter amounts not indices");
        reject(()->counter.response(List.of(4,0)));reject(()->counter.response(List.of(1,2)));reject(()->counter.response(List.of(-1,5)));
        b=buf().put((byte)23).put((byte)0).put((byte)0).putInt(8).putInt(1).putInt(2).putInt(1);
        sumCard(b,100001,2);b.putInt(3);sumCard(b,100002,3|(6<<16));sumCard(b,100003,3);sumCard(b,100004,1);
        var sum=FfaPrompt.parse(bytes(b),-1);
        check(sum.response(List.of(0)).length==12,"mandatory plus flexible level");
        check(sum.response(List.of(0,1)).length==16,"mandatory plus two materials");
        reject(()->sum.response(List.of(1)));reject(()->sum.response(List.of(0,0)));
        b=buf().put((byte)23).put((byte)0).put((byte)1).putInt(7).putInt(0).putInt(0).putInt(0).putInt(3);
        sumCard(b,100001,4);sumCard(b,100002,4);sumCard(b,100003,4);var atLeast=FfaPrompt.parse(bytes(b),-1);
        check(atLeast.response(List.of(0,1)).length==16,"at least");reject(()->atLeast.response(List.of(0,1,2)));
        b=buf().put((byte)142).put((byte)0).put((byte)2).putLong(1).putLong(0x4000010200000000L);
        var announce=FfaPrompt.parse(bytes(b),-1);
        check(announce.isDeclarable(100001,new long[]{0,0,17,1000,1000,4,1,1}),"monster");
        check(!announce.isDeclarable(100002,new long[]{0,0,2,0,0,0,0,0}),"spell excluded");
        check(!announce.isDeclarable(100002,new long[]{100001,0,17,0,0,4,1,1}),"alias excluded");
        check(ByteBuffer.wrap(announce.response(List.of(99999999))).order(ByteOrder.LITTLE_ENDIAN).getInt()==99999999,"declaration code");
        var rps=FfaPrompt.parse(new byte[]{(byte)132,0},-1);
        check(ByteBuffer.wrap(rps.response(List.of(2))).order(ByteOrder.LITTLE_ENDIAN).getInt()==3,"RPS");
        System.out.println("PASS prompt wire: counters, exact/at-least material sum, declaration filter, RPS");
    }
    static final NativeFfa.Source SRC=new NativeFfa.Source(){
        public long[] readCard(int id){if(id==0)return new long[]{0,0,17,1000,1000,4,1,1};return (id>=100000001&&id<100001000)?new long[]{0,0,33,1000,1000,4,1,1}:null;}
        public byte[] readScript(String n){
            String body;
            if(n.equals("constant.lua"))body="DMGX_FIXTURE_CONSTANT=1";
            else if(n.equals("utility.lua"))body="assert(DMGX_FIXTURE_CONSTANT==1); aux={}; function GetID() return self_table,self_code end";
            else if(n.equals("c0.lua"))body="-- internal sentinel";
            else if(n.matches("c[0-9]+[.]lua"))body="""
                local s,id=GetID()
                function s.initial_effect(c)
                  local e=Effect.CreateEffect(c)
                  e:SetType(0x40)
                  e:SetRange(4)
                  e:SetCountLimit(1)
                  e:SetOperation(s.run)
                  c:RegisterEffect(e)
                end
                function s.run(e,tp)
                  local g=Duel.GetFieldGroup(tp,2,0)
                  local sg=g:SelectWithSumEqual(tp,Card.GetLevel,8,2,2)
                  if #sg~=2 then error('incorrect material sum') end
                  local code=Duel.AnnounceCard(tp,1)
                  if code~=100000001 then error('incorrect announcement') end
                  local c=e:GetHandler()
                  local tc=sg:GetFirst()
                  Duel.SpecialSummon(tc,0,tp,tp,false,false,1)
                  c:AddCounter(0x1001,2)
                  tc:AddCounter(0x1001,2)
                  Duel.RemoveCounter(tp,1,0,0x1001,2,0x40)
                  if c:GetCounter(0x1001)~=1 or tc:GetCounter(0x1001)~=1 then error('incorrect counters') end
                  local a=Duel.GetLP(tp)
                  Duel.SetLP(tp,a+123)
                end
                """;
            else return null;
            return body.getBytes(StandardCharsets.UTF_8);
        }
    };
    static void duel(int seats){
        int[][] main=new int[seats][40],extra=new int[seats][0];for(int i=0;i<seats;i++)for(int j=0;j<40;j++)main[i][j]=100000001+i*100+j;
        long h=NativeFfa.create(SRC,seats,new long[]{1,2,3,4},main,extra);
        try{
            boolean sum=false,announce=false,counter=false,summon=false,activate=false;
            FfaLan.Gate gate=new FfaLan.Gate(h,seats,SRC);
            for(int j=0;j<80;j++){
                int[] snap=NativeFfa.snapshot(h,0);
                check(snap[9]==0&&snap[7]>=0,"engine stopped: "+NativeFfa.error(h));
                if(snap[11]==8123){check(sum&&announce&&counter,"actual prompts received");System.out.println("PASS native "+seats+" seats: summon, material sum, card declaration, counter selection, effect resolves");return;}
                var p=FfaPrompt.parse(NativeFfa.prompt(h,snap[7]),snap[10]);List<Integer> answer=null;
                if(p.kind==11&&!summon){for(int i=0;i<p.choices.size();i++)if(p.choices.get(i).label.equals("อัญเชิญปกติ")){answer=List.of(i);summon=true;break;}}
                else if(p.kind==11&&!activate){for(int i=0;i<p.choices.size();i++)if(p.choices.get(i).label.equals("ใช้เอฟเฟกต์")){answer=List.of(i);activate=true;break;}}
                else if(p.kind==18||p.kind==19)answer=List.of(0);
                else if(p.kind==16){for(int i=0;i<p.choices.size();i++)if(p.choices.get(i).value==-1){answer=List.of(i);break;}}
                else if(p.kind==22){counter=true;reject(()->p.response(List.of(0,0)));answer=List.of(1,1);}
                else if(p.kind==23){sum=true;reject(()->p.response(List.of(0)));answer=List.of(0,1);}
                else if(p.kind==142){announce=true;check(p.isDeclarable(100000001,SRC.readCard(100000001)),"actual card eligible");
                    reject(()->gate.submit(snap[7],snap[6],List.of(999999999)));answer=List.of(100000001);}
                check(answer!=null,"unexpected prompt "+p.kind+": "+p.choices.stream().map(c->c.label).toList());
                gate.submit(snap[7],snap[6],answer);
            }
            throw new AssertionError("effect did not resolve");
        }finally{NativeFfa.close(h);}
    }
    public static void main(String[] args){wire();duel(3);duel(4);}
}
