// SPDX-License-Identifier: AGPL-3.0-or-later
package io.github.edo9300.edopro.ffa;
import java.nio.file.Path;
import java.util.*;
import static io.github.edo9300.edopro.ffa.FfaActualEffectTest.*;
import static io.github.edo9300.edopro.ffa.FfaAdditionalEffectTest.*;

/** Exact further private 3/4-seat scenarios; no card IDs or protected texts embedded. */
public final class FfaThirdEffectTest {
 static int position(long h,int viewer,int owner,int code){
  int[] s=state(h,viewer);int off=11+6*s[0];int cnt=s[off++];
  for(int i=0;i<cnt;i++,off+=8)if(s[off]==owner&&s[off+1]==4&&s[off+3]==1&&(code==0||s[off+4]==code))return s[off+5];
  return 0;
 }
 static int visibleCount(long h,int viewer,int owner,int loc,int code){
  int[] s=state(h,viewer);int off=11+6*s[0],cnt=s[off++],r=0;
  for(int i=0;i<cnt;i++,off+=8)if(s[off]==owner&&s[off+1]==loc&&s[off+3]==1&&s[off+4]==code)r++;
  return r;
 }
 static int lp(long h,int seat){return state(h,0)[11+6*seat];}
 static int chooseOpponent(FfaPrompt p,int target){
  int i=choice(p,"ผู้เล่น "+(target+1),0);
  if(i>=0)return i;
  if(p.choices.stream().anyMatch(c->c.label.startsWith("ผู้เล่น ")))throw new AssertionError("desired opponent not offered "+describe(p));
  return 0;
 }
 static class BattleEvents {boolean targeted,triggered;}
 static BattleEvents battleSettle(long h,int target,int targetCode,int effect,int effectSeat){
  BattleEvents e=new BattleEvents();
  for(int k=0;k<250;k++){
   FfaPrompt p=prompt(h);if(p.kind==10||p.kind==11)return e;
   int i=-1;
   if(p.kind==15){i=exact(p,target,targetCode);check(i>=0&&p.min==1,"battle target not offered "+describe(p));e.targeted=true;}
   else if(p.kind==14){i=chooseOpponent(p,target);if(p.choices.get(i).label.startsWith("ผู้เล่น "))e.targeted=true;}
   else if(p.kind==16){if(p.seat==effectSeat&&effect>0){i=choice(p,"เชนเอฟเฟกต์",effect);if(i>=0)e.triggered=true;}if(i<0)i=value(p,-1);}
   else if(p.kind==12||p.kind==13){boolean yes=p.seat==effectSeat&&effect>0;i=value(p,yes?1:0);if(yes)e.triggered=true;}
   else if(p.kind==18||p.kind==19)i=0;
   check(i>=0,"unsupported battle prompt "+describe(p));choose(h,p,i);
  }throw new AssertionError("battle settle limit");
 }
 static void enterBattle(long h){begin(h,"Battle Phase",0);settleUntil(h,10,0,0,0,0);}
 static void main2(long h){begin(h,"Main Phase 2",0);settleUntil(h,11,0,0,0,0);}
 static void finishBattle(long h,int next){begin(h,"End Phase",0);settleUntil(h,11,0,0,0,0);check(state(h,0)[1]==next,"battle end turn");}
 static void setAt(int[] d,int id){d[0]=id;d[39]=id;}
 static void moon(Source src,int n,int spell){
  long h=room(src,n,spell,0,0,0);try{pass(h,1);for(int p=1;p<n;p++){command(h,SUMMON,0,p);pass(h,(p+1)%n);}
   int target=2,code=fieldCode(h,target);begin(h,ACTIVATE,spell);Events e=settleUntil(h,11,0,0,target,code);
   check(e.selected&&position(h,target,target,code)==8,"target not face-down defense");
   for(int p=1;p<n;p++)if(p!=target)check(position(h,p,p,0)==1||position(h,p,p,0)==4,"unselected monster position changed");
   check(visibleCount(h,0,target,4,code)==0,"face-down identity exposed");
   System.out.println("PASS actual nonadjacent face-down target "+n+" seats");
  }finally{NativeFfa.close(h);}
 }
 static void bounce(Source src,int n,int trap,int draw){
  int[][] d=decks(src,n,draw,0,trap,2);long h=create(src,d);try{
   command(h,SUMMON,0,0);int code=fieldCode(h,0);pass(h,1);
   for(int p=1;p<n;p++){if(p==2)command(h,SET,trap,p);else command(h,SUMMON,0,p);pass(h,(p+1)%n);}
   int before=hand(h,0);begin(h,ACTIVATE,draw);Events e=settleUntil(h,11,trap,2,0,code);
   check(e.triggered&&e.selected&&cardsAt(h,0,4,code)==0&&cardsAt(h,0,2,code)>=1&&hand(h,0)==before+2,"return target or draw result wrong");
   check(cardsAt(h,1,4,0)==1&&cardsAt(h,2,16,trap)==1,"unselected field/trap state wrong");
   System.out.println("PASS actual remote chain returns target to hand "+n+" seats");
  }finally{NativeFfa.close(h);}
 }
 static void banish(Source src,int n,int lady){
  long h=room(src,n,lady,0,0,0);try{command(h,SUMMON,lady,0);pass(h,1);for(int p=1;p<n;p++){command(h,SUMMON,0,p);pass(h,(p+1)%n);}
   int code=fieldCode(h,2);enterBattle(h);begin(h,"โจมตี",lady);BattleEvents e=battleSettle(h,2,code,lady,0);
   check(e.targeted&&e.triggered&&cardsAt(h,0,32,lady)==1&&cardsAt(h,2,32,code)==1,"battle banish did not resolve both cards");
   check(cardsAt(h,1,4,0)==1,"unselected field changed");
   System.out.println("PASS actual battle-trigger banish both target cards "+n+" seats");
  }finally{NativeFfa.close(h);}
 }
 static void blockedBattle(long h,int next){
  FfaPrompt p=prompt(h);int i=choice(p,"Battle Phase",0);
  if(i>=0){choose(h,p,i);settleUntil(h,10,0,0,0,0);check(choice(prompt(h),"โจมตี",0)<0,"continuous protection failed to block attacker");finishBattle(h,next);}
  else{check(choice(p,"End Phase",0)>=0,"no expected end");pass(h,next);}
 }
 static void gravity(Source src,int n,int bind,int draw,int mst){
  int[][] d=decks(src,n,draw,0,mst,0);setAt(d[2],bind);long h=create(src,d);
  try{for(int p=0;p<n;p++){command(h,SUMMON,0,p);if(p==2)command(h,SET,bind,p);pass(h,(p+1)%n);}
   begin(h,ACTIVATE,draw);Events e=settleUntil(h,11,bind,2,-1,0);
   check(e.triggered&&cardsAt(h,2,8,bind)==1,"continuous trap not active");
   for(int p=0;p<n;p++)blockedBattle(h,(p+1)%n);
   begin(h,ACTIVATE,mst);settleUntil(h,11,0,0,2,bind);
   check(cardsAt(h,2,8,bind)==0&&cardsAt(h,2,16,bind)==1,"continuous trap not removed");
   enterBattle(h);check(choice(prompt(h),"โจมตี",0)>=0,"attack not restored after removal");
   System.out.println("PASS actual all-seat continuous battle restriction and removal "+n+" seats");
  }finally{NativeFfa.close(h);}
 }
 static void protection(Source src,int n,int reaper,int boost){
  int[][] d=decks(src,n,boost,0,reaper,2);long h=create(src,d);
  try{command(h,SUMMON,0,0);int attacker=fieldCode(h,0),atk=monsterAtk(h,0);pass(h,1);
   for(int p=1;p<n;p++){if(p==2)command(h,SUMMON,reaper,p);else command(h,SUMMON,0,p);pass(h,(p+1)%n);}
   int before=lp(h,2);enterBattle(h);begin(h,"โจมตี",attacker);BattleEvents e=battleSettle(h,2,reaper,0,-1);
   check(e.targeted&&cardsAt(h,2,4,reaper)==1&&lp(h,2)==before-Math.max(0,atk-300),"battle protection or LP wrong");
   main2(h);begin(h,ACTIVATE,boost);Events target=settleUntil(h,11,0,0,2,reaper);
   check(target.selected&&cardsAt(h,2,4,reaper)==0&&cardsAt(h,2,16,reaper)==1,"targeted continuous self-destruction failed");
   System.out.println("PASS actual battle protection and target self-destruction "+n+" seats");
  }finally{NativeFfa.close(h);}
 }
 static void battleTrap(Source src,int n,int trap,boolean cylinder){
  int[][] d=decks(src,n,trap,2,0,0);long h=create(src,d);
  try{for(int p=0;p<n;p++){command(h,SUMMON,0,p);if(p==2)command(h,SET,trap,p);pass(h,(p+1)%n);}
   int atk=monsterAtk(h,0),attacker=fieldCode(h,0),target=fieldCode(h,2);int[] old=new int[n];for(int p=0;p<n;p++)old[p]=lp(h,p);
   enterBattle(h);begin(h,"โจมตี",attacker);BattleEvents e=battleSettle(h,2,target,trap,2);
   check(e.targeted&&e.triggered&&cardsAt(h,2,16,trap)==1,"battle trap trigger missing");
   if(cylinder){check(cardsAt(h,0,4,attacker)==1&&lp(h,0)==old[0]-atk,"attack negation damage target mismatch");}
   else{check(cardsAt(h,0,4,attacker)==0&&cardsAt(h,0,16,attacker)==1&&lp(h,0)==old[0],"attacking opponent destruction mismatch");}
   for(int p=1;p<n;p++){check(cardsAt(h,p,4,0)==1,"non-attacking seat changed");check(lp(h,p)==old[p],"non-attacking LP changed");}
   System.out.println("PASS actual "+(cylinder?"attack negate and attacking-seat damage":"attacking-seat battle destruction")+" "+n+" seats");
  }finally{NativeFfa.close(h);}
 }
 static void discardNegate(Source src,int n,int trap,int draw){
  int[][] d=decks(src,n,draw,0,trap,2);long h=create(src,d);
  try{pass(h,1);for(int p=1;p<n;p++){if(p==2)command(h,SET,trap,p);pass(h,(p+1)%n);}
   int a=hand(h,0),b=hand(h,2),oldLP=lp(h,2);
   begin(h,ACTIVATE,draw);Events e=settleUntil(h,11,trap,2,2,0);
   check(e.triggered&&e.selected&&hand(h,0)==a-1&&hand(h,2)==b-1&&lp(h,2)==oldLP,"discard negate/cost wrong");
   check(cardsAt(h,0,16,draw)==1&&cardsAt(h,2,16,trap)==1&&cardsAt(h,2,16,0)==2,"discard/negated spell location wrong");
   System.out.println("PASS actual discard cost and remote spell negation "+n+" seats");
  }finally{NativeFfa.close(h);}
 }
 static void steal(Source src,int n,int spell){
  long h=room(src,n,spell,0,0,0);try{pass(h,1);for(int p=1;p<n;p++){command(h,SUMMON,0,p);pass(h,(p+1)%n);}
   int code=fieldCode(h,2);begin(h,ACTIVATE,spell);Events e=settleUntil(h,11,0,0,2,code);
   check(e.selected&&cardsAt(h,0,4,code)==1&&cardsAt(h,2,4,0)==0,"control switch failed");
   pass(h,1);check(cardsAt(h,0,4,0)==0&&cardsAt(h,2,4,code)==1,"end-phase control return failed");
   System.out.println("PASS actual temporary nonadjacent control and return "+n+" seats");
  }finally{NativeFfa.close(h);}
 }
 static void specialDiscard(Source src,int n,int monster){
  long h=room(src,n,monster,0,0,0);
  try{int before=hand(h,0);begin(h,SPECIAL,monster);boolean selected=false;int discarded=0;
   for(int k=0;k<100;k++){FfaPrompt p=prompt(h);if(p.kind==11)break;int i=-1;
    if(p.kind==26){
     if(!selected){for(int j=0;j<p.choices.size();j++)if(p.choices.get(j).label.equals("เลือก")&&p.choices.get(j).code!=monster){i=j;discarded=p.choices.get(j).code;selected=true;break;}}
     else i=value(p,-1);
    }else if(p.kind==15){i=exact(p,0,0);check(i>=0,"discard choice");discarded=p.choices.get(i).code;selected=true;}
    else if(p.kind==16)i=value(p,-1);else if(p.kind==18||p.kind==19)i=0;
    check(i>=0,"unsupported discard-summon prompt "+describe(p));choose(h,p,i);
   }
   check(selected&&hand(h,0)==before-2&&cardsAt(h,0,4,monster)==1&&cardsAt(h,0,16,discarded)==1,"discard summon state wrong");
   System.out.println("PASS actual discard-cost special summon "+n+" seats");
  }finally{NativeFfa.close(h);}
 }
 static void oneOpponent(Source src,int n,int spell){
  long h=room(src,n,spell,0,0,0);
  try{for(int p=0;p<n;p++){command(h,SUMMON,0,p);pass(h,(p+1)%n);}
   begin(h,ACTIVATE,spell);boolean selected=false;
   for(int k=0;k<250;k++){FfaPrompt p=prompt(h);if(p.kind==11)break;int i=-1;
    if(p.kind==14){i=chooseOpponent(p,2);if(p.choices.get(i).label.equals("ผู้เล่น 3"))selected=true;}
    else if(p.kind==16)i=value(p,-1);else if(p.kind==18||p.kind==19)i=0;
    check(i>=0,"unexpected one-opponent prompt "+describe(p));choose(h,p,i);
   }
   check(selected&&cardsAt(h,2,4,0)==0&&cardsAt(h,2,16,0)==1,"one declared opponent not explicitly selected/destroyed");
   for(int p=0;p<n;p++)if(p!=2)check(cardsAt(h,p,4,0)==1,"unselected seat destroyed");
   System.out.println("PASS diagnostic explicit one-opponent interpretation "+n+" seats (not enabled)");
  }finally{NativeFfa.close(h);}
 }
 public static void main(String[] a)throws Exception{
  if(a.length!=14&&a.length!=15)throw new IllegalArgumentException("fixture moon bounce banish gravity reaper jammer mirror cylinder control discard draw mst boost [optional oneOpponent diagnostic ID]");
  Source src=new Source(Path.of(a[0]));int[] id=Arrays.stream(a).skip(1).mapToInt(Integer::parseInt).toArray();int failed=0;
  for(int n:new int[]{3,4})for(String sc:(a.length==15?new String[]{"moon","bounce","banish","gravity","protection","jammer","mirror","cylinder","control","discard","oneOpponent"}:new String[]{"moon","bounce","banish","gravity","protection","jammer","mirror","cylinder","control","discard"}))try{
   switch(sc){case "moon":moon(src,n,id[0]);break;case "bounce":bounce(src,n,id[1],id[10]);break;case "banish":banish(src,n,id[2]);break;case "gravity":gravity(src,n,id[3],id[10],id[11]);break;case "protection":protection(src,n,id[4],id[12]);break;case "jammer":discardNegate(src,n,id[5],id[10]);break;case "mirror":battleTrap(src,n,id[6],false);break;case "cylinder":battleTrap(src,n,id[7],true);break;case "control":steal(src,n,id[8]);break;case "discard":specialDiscard(src,n,id[9]);break;case "oneOpponent":oneOpponent(src,n,id[13]);break;}
  }catch(Throwable t){failed++;System.out.println("FAIL "+sc+" seats="+n+" "+t);t.printStackTrace(System.out);}
  if(failed>0)throw new AssertionError("failed scenarios="+failed);
 }
}
