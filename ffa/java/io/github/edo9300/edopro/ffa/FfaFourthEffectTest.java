// SPDX-License-Identifier: AGPL-3.0-or-later
package io.github.edo9300.edopro.ffa;
import java.nio.file.Path;
import java.util.*;
import static io.github.edo9300.edopro.ffa.FfaActualEffectTest.*;
import static io.github.edo9300.edopro.ffa.FfaAdditionalEffectTest.*;
import static io.github.edo9300.edopro.ffa.FfaThirdEffectTest.*;

/** Private stock effect scenarios, card IDs provided by the caller. */
public final class FfaFourthEffectTest {
 static int cardStat(long h,int owner,int code,int offset){
  int[] st=state(h,owner);int off=11+6*st[0],cnt=st[off++];
  for(int i=0;i<cnt;i++,off+=8)if(st[off]==owner&&st[off+1]==4&&st[off+3]==1&&(code==0||st[off+4]==code))return st[off+offset];
  throw new AssertionError("monster stat missing");
 }
 static void twoMode(Source src,int n,int spell,boolean steal){
  long h=room(src,n,spell,0,0,0);
  try{if(steal)command(h,SUMMON,0,0);int cost=steal?fieldCode(h,0):0;pass(h,1);
   for(int p=1;p<n;p++){command(h,SUMMON,0,p);pass(h,(p+1)%n);}
   int target=2,code=fieldCode(h,target);begin(h,ACTIVATE,spell);
   boolean mode=false,selected=false,paid=!steal;
   for(int k=0;k<250;k++){
    FfaPrompt p=prompt(h);if(p.kind==11)break;int i=-1;
    if(p.kind==14){if(p.choices.stream().anyMatch(c->c.label.startsWith("ผู้เล่น ")))i=chooseOpponent(p,target);else{i=steal?1:0;mode=true;}}
    else if(p.kind==15||p.kind==20){i=exact(p,paid?target:0,paid?code:cost);check(i>=0,"mode target/cost not offered "+describe(p));if(paid)selected=true;else paid=true;}
    else if(p.kind==26){if(!paid){i=exact(p,0,cost);check(i>=0,"release choice");paid=true;}else i=value(p,-1);}
    else if(p.kind==16)i=value(p,-1);else if(p.kind==18||p.kind==19)i=0;
    check(i>=0,"unhandled mode prompt "+describe(p));choose(h,p,i);
   }
   check(selected&&paid,"mode target/cost not completed");
   if(steal){check(cardsAt(h,0,16,cost)==1&&cardsAt(h,0,4,code)==1&&cardsAt(h,target,4,0)==0,"temporary control/cost state");pass(h,1);check(cardsAt(h,target,4,code)==1&&cardsAt(h,0,4,0)==0,"end-phase return");}
   else check(position(h,target,target,code)==4,"position mode did not switch to face-up defense");
   check(cardsAt(h,1,4,0)==1,"unselected target affected");
  }finally{NativeFfa.close(h);}
 }
 static void linkedRevival(Source src,int n,int trap,int global,int mst){
  int[][] d=decks(src,n,trap,0,0,0);setAt(d[1],global);d[1][2]=mst;d[1][38]=mst;
  long h=create(src,d);try{
   command(h,SUMMON,0,0);int code=fieldCode(h,0);command(h,SET,trap,0);pass(h,1);
   command(h,ACTIVATE,global,1);check(cardsAt(h,0,16,code)==1,"GY setup failure");pass(h,2);
   for(int p=2;p<n;p++)pass(h,(p+1)%n);
   begin(h,ACTIVATE,trap);Events e=settleUntil(h,11,0,0,0,code);
   check(e.selected&&cardsAt(h,0,4,code)==1&&cardsAt(h,0,16,code)==0&&cardsAt(h,0,8,trap)==1,"linked revive wrong");
   pass(h,1);begin(h,ACTIVATE,mst);settleUntil(h,11,0,1,0,trap);
   check(cardsAt(h,0,8,trap)==0&&cardsAt(h,0,16,trap)==1&&cardsAt(h,0,4,code)==0&&cardsAt(h,0,16,code)==1,"link destruction wrong");
   System.out.println("PASS actual continuous linked revival and destruction "+n+" seats");
  }finally{NativeFfa.close(h);}
 }
 static void graveSearch(Source src,int n,int monster,int target,int global,String marker){
  int[][] d=decks(src,n,monster,0,global,0);d[0][20]=target;long h=create(src,d);
  try{check(cardsAt(h,0,2,target)==0,"search target initially in hand");
   command(h,SUMMON,monster,0);int before=hand(h,0);
   begin(h,ACTIVATE,global);Events e=settleUntil(h,11,monster,0,0,target);
   check(e.selected&&hand(h,0)==before&&cardsAt(h,0,2,target)==1&&cardsAt(h,0,16,monster)==1,"grave search state wrong triggered="+e.triggered+" selected="+e.selected+" hand="+hand(h,0)+" expected="+before+" target="+cardsAt(h,0,2,target)+" grave="+cardsAt(h,0,16,monster));
   System.out.println("PASS actual "+marker+" "+n+" seats");
  }finally{NativeFfa.close(h);}
 }
 static void deckSearch(Source src,int n,int spell,int target){
  int[][] d=decks(src,n,spell,0,0,0);d[0][20]=target;long h=create(src,d);
  try{int before=hand(h,0);check(cardsAt(h,0,2,target)==0,"target already in hand");
   begin(h,ACTIVATE,spell);Events e=settleUntil(h,11,0,0,0,target);
   check(e.selected&&hand(h,0)==before&&cardsAt(h,0,2,target)==1&&cardsAt(h,0,16,spell)==1,"deck search state");
   System.out.println("PASS actual warrior deck search "+n+" seats");
  }finally{NativeFfa.close(h);}
 }
 static void extraNormal(Source src,int n,int spell){
  long h=room(src,n,spell,0,0,0);
  try{command(h,SUMMON,0,0);check(choice(prompt(h),SUMMON,0)<0,"normal summon not exhausted");
   command(h,ACTIVATE,spell,0);command(h,SUMMON,0,0);
   check(cardsAt(h,0,4,0)==2&&choice(prompt(h),SUMMON,0)<0,"extra normal summon count wrong");
   System.out.println("PASS actual additional normal summon limit "+n+" seats");
  }finally{NativeFfa.close(h);}
 }
 static void spellField(Source src,int n,int spell,int setSpell,boolean bounce){
  int[][] d=decks(src,n,spell,0,setSpell,0);for(int p=1;p<n;p++)setAt(d[p],setSpell);
  long h=create(src,d);
  try{for(int p=0;p<n;p++){command(h,SET,setSpell,p);pass(h,(p+1)%n);}
   int[] hand=new int[n];for(int p=0;p<n;p++)hand[p]=hand(h,p);
   command(h,ACTIVATE,spell,0);
   for(int p=0;p<n;p++){check(cardsAt(h,p,8,setSpell)==0,"set spell still present");
    if(bounce)check(hand(h,p)==hand[p]+(p==0?0:1),"return-to-hand count wrong");
    else check(cardsAt(h,p,16,setSpell)==1,"destroyed spell not in GY");
   }
   check(cardsAt(h,0,16,spell)==1,"activated spell not spent");
   System.out.println("PASS actual all-seat spell-trap "+(bounce?"return":"destruction")+" "+n+" seats");
  }finally{NativeFfa.close(h);}
 }
 static void statSwap(Source src,int n,int spell,int asymmetricNormal){
  int[][] d=decks(src,n,spell,0,0,0);for(int p=0;p<n;p++){d[p][2]=asymmetricNormal;d[p][38]=asymmetricNormal;}
  long h=create(src,d);
  try{for(int p=0;p<n;p++){command(h,SUMMON,asymmetricNormal,p);pass(h,(p+1)%n);}
   int[] atk=new int[n],def=new int[n];for(int p=0;p<n;p++){atk[p]=cardStat(h,p,0,6);def[p]=cardStat(h,p,0,7);check(atk[p]!=def[p],"nontrivial ATK/DEF fixture required");}
   command(h,ACTIVATE,spell,0);
   for(int p=0;p<n;p++)check(cardStat(h,p,0,6)==def[p]&&cardStat(h,p,0,7)==atk[p],"field stat swap wrong seat "+p);
   pass(h,1);for(int p=0;p<n;p++)check(cardStat(h,p,0,6)==atk[p]&&cardStat(h,p,0,7)==def[p],"swap did not expire");
   System.out.println("PASS actual all-seat ATK-DEF swap and expiry "+n+" seats");
  }finally{NativeFfa.close(h);}
 }
 static void targetProtection(Source src,int n,int lord,int dragon,int doubleSummon,int moon){
  int[][] d=decks(src,n,lord,0,moon,0);setAt(d[2],dragon);d[2][1]=doubleSummon;d[2][38]=doubleSummon;
  long h=create(src,d);
  try{command(h,SUMMON,lord,0);pass(h,1);
   for(int p=1;p<n;p++){if(p==2){command(h,SUMMON,dragon,p);command(h,ACTIVATE,doubleSummon,p);
     FfaPrompt q=prompt(h);int normal=-1;for(var c:q.choices)if(c.label.equals(SUMMON)&&c.code!=dragon){normal=c.code;break;}
     check(normal>0,"second unprotected target absent");command(h,SUMMON,normal,p);
    }else command(h,SUMMON,0,p);pass(h,(p+1)%n);}
   begin(h,ACTIVATE,moon);boolean selected=false;int selectedCode=0;
   for(int k=0;k<250;k++){
    FfaPrompt p=prompt(h);if(p.kind==11)break;int i=-1;
    if(p.kind==14)i=chooseOpponent(p,2);
    else if(p.kind==15){
     check(p.choices.stream().noneMatch(c->c.code==dragon),"protected Dragon offered as target");
     i=exact(p,2,0);check(i>=0,"unprotected monster not offered");selectedCode=p.choices.get(i).code;selected=true;
    }else if(p.kind==16)i=value(p,-1);else if(p.kind==18||p.kind==19)i=0;
    check(i>=0,"target protection prompt "+describe(p));choose(h,p,i);
   }
   check(selected&&selectedCode!=dragon&&position(h,2,2,dragon)==1&&position(h,2,2,selectedCode)==8,"protected Dragon or unprotected target state wrong");
   System.out.println("PASS actual cross-seat Dragon target protection "+n+" seats");
  }finally{NativeFfa.close(h);}
 }
 static void trapBattle(Source src,int n,int trap,String kind,int attackMonster,int defendMonster){
  int[][] d=decks(src,n,trap,2,0,0);setAt(d[0],attackMonster);d[2][1]=defendMonster;d[2][38]=defendMonster;long h=create(src,d);
  try{
   for(int p=0;p<n;p++){command(h,SUMMON,p==0?attackMonster:p==2?defendMonster:0,p);if(p==2)command(h,SET,trap,p);pass(h,(p+1)%n);}
   check(monsterAtk(h,0)>monsterAtk(h,2),"battle fixture attacker must exceed defender ATK");
   int[] old=new int[n];for(int p=0;p<n;p++)old[p]=lp(h,p);
   int attacker=fieldCode(h,0),target=fieldCode(h,2);enterBattle(h);begin(h,"โจมตี",attacker);BattleEvents e=battleSettle(h,2,target,trap,2);
   check(e.targeted&&e.triggered&&cardsAt(h,2,16,trap)==1,"trap didn't resolve");
   if(kind.equals("destroy"))check(cardsAt(h,0,4,attacker)==0&&cardsAt(h,0,16,attacker)==1,"attacker not destroyed");
   else check(cardsAt(h,0,4,attacker)==1&&cardsAt(h,2,4,target)==1,"battle protection/negation wrong");
   for(int p=0;p<n;p++)check(lp(h,p)==old[p],"unexpected battle damage");
   if(kind.equals("end"))check(prompt(h).kind==11,"attack negate did not end battle phase");
   System.out.println("PASS actual "+(kind.equals("destroy")?"targeted attacking monster destruction":kind.equals("end")?"attack negate and end battle":"battle damage and destruction protection")+" "+n+" seats");
  }finally{NativeFfa.close(h);}
 }
 static void summonTrap(Source src,int n,int trap,int target,String kind){
  int[][] d=decks(src,n,trap,2,0,0);setAt(d[0],target);long h=create(src,d);
  try{pass(h,1);for(int p=1;p<n;p++){command(h,SUMMON,0,p);if(p==2)command(h,SET,trap,p);pass(h,(p+1)%n);}
   begin(h,SUMMON,target);Events e=settleUntil(h,11,trap,2,0,target);
   check(e.triggered&&cardsAt(h,2,16,trap)==1&&cardsAt(h,0,4,target)==0,"summon trap not resolved");
   check(cardsAt(h,0,kind.equals("banish")?32:16,target)==1,"summoned target location wrong");
   for(int p=1;p<n;p++)check(cardsAt(h,p,4,0)==(kind.equals("global")?0:1),"unselected/global seat field wrong");
   System.out.println("PASS actual "+(kind.equals("global")?"global summon-trigger destruction":kind.equals("banish")?"summon-trigger destruction and banish":"summon-trigger targeted destruction")+" "+n+" seats");
  }finally{NativeFfa.close(h);}
 }
 static void recruit(Source src,int n,int monster,int target,int attacker){
  int[][] d=decks(src,n,monster,2,0,0);setAt(d[0],attacker);d[2][20]=target;
  long h=create(src,d);
  try{command(h,SUMMON,attacker,0);pass(h,1);
   for(int p=1;p<n;p++){if(p==2)command(h,SUMMON,monster,p);pass(h,(p+1)%n);}
   enterBattle(h);begin(h,"โจมตี",attacker);boolean attacked=false,triggered=false,searched=false;
   for(int k=0;k<250;k++){
    FfaPrompt p=prompt(h);if(p.kind==10||p.kind==11)break;int i=-1;
    if(p.kind==14)i=chooseOpponent(p,2);
    else if(p.kind==15){i=exact(p,2,attacked?target:monster);check(i>=0,"recruit/attack selection missing "+describe(p));if(attacked)searched=true;else attacked=true;}
    else if(p.kind==16){if(p.seat==2){i=choice(p,"เชนเอฟเฟกต์",monster);if(i>=0)triggered=true;}if(i<0)i=value(p,-1);}
    else if(p.kind==12||p.kind==13){i=value(p,p.seat==2?1:0);if(p.seat==2)triggered=true;}
    else if(p.kind==18||p.kind==19)i=0;check(i>=0,"recruit prompt "+describe(p));choose(h,p,i);
   }
   check(attacked&&triggered&&searched&&cardsAt(h,2,16,monster)==1&&cardsAt(h,2,4,target)==1,"battle recruit wrong");
   System.out.println("PASS actual battle-destroyed recruiter special summon "+n+" seats");
  }finally{NativeFfa.close(h);}
 }
 static void recover(Source src,int n,int spell,int global,int warrior,boolean discard){
  int[][] d=decks(src,n,spell,0,global,0);d[0][3]=warrior;d[0][37]=warrior;long h=create(src,d);
  try{command(h,SUMMON,warrior,0);command(h,ACTIVATE,global,0);check(cardsAt(h,0,16,warrior)==1,"recovery fixture GY missing");
   int before=hand(h,0),discarded=0;boolean selected=false;begin(h,ACTIVATE,spell);
   for(int k=0;k<250;k++){
    FfaPrompt p=prompt(h);if(p.kind==11)break;int i=-1;
    if(p.kind==15){for(int j=0;j<p.choices.size();j++){var c=p.choices.get(j);if(c.loc==16&&c.code==warrior){i=j;selected=true;break;}}
     if(i<0&&discard){for(int j=0;j<p.choices.size();j++){var c=p.choices.get(j);if(c.loc==2&&c.code!=warrior){i=j;discarded=c.code;break;}}}
    }else if(p.kind==16)i=value(p,-1);else if(p.kind==18||p.kind==19||p.kind==14)i=0;
    check(i>=0,"recovery prompt "+describe(p));choose(h,p,i);
   }
   check(selected&&cardsAt(h,0,16,warrior)==0&&cardsAt(h,0,2,warrior)>=1&&hand(h,0)==before-(discard?1:0),"recovery hand state wrong");
   if(discard)check(discarded>0&&cardsAt(h,0,16,discarded)>=1,"discard not paid");
   System.out.println("PASS actual "+(discard?"discard and monster GY recovery":"warrior GY recovery")+" "+n+" seats");
  }finally{NativeFfa.close(h);}
 }
 static void multiBounce(Source src,int n,int monster){
  long h=room(src,n,monster,0,0,0);try{command(h,SET_MON,monster,0);pass(h,1);for(int p=1;p<n;p++){command(h,SUMMON,0,p);pass(h,(p+1)%n);}
   int a=fieldCode(h,1),b=fieldCode(h,2);int h1=hand(h,1),h2=hand(h,2);begin(h,FLIP,monster);
   boolean selected=false;
   for(int k=0;k<250;k++){
    FfaPrompt p=prompt(h);if(p.kind==11)break;int i=-1;
    if(p.kind==15){int x=exact(p,1,a),y=exact(p,2,b);check(x>=0&&y>=0&&x!=y&&p.max>=2,"multi-opponent target set not offered "+describe(p));
     int[] state=state(h,0);NativeFfa.respond(h,state[7],state[6],p.response(List.of(x,y)));selected=true;continue;
    }else if(p.kind==16){i=choice(p,"เชนเอฟเฟกต์",monster);if(i<0)i=value(p,-1);}
    else if(p.kind==12||p.kind==13)i=value(p,1);else if(p.kind==14||p.kind==18||p.kind==19)i=0;
    check(i>=0,"multibounce prompt "+describe(p));choose(h,p,i);
   }
   check(selected&&cardsAt(h,1,4,0)==0&&cardsAt(h,2,4,0)==0&&hand(h,1)==h1+1&&hand(h,2)==h2+1,"multi-seat exact bounce failed");
   if(n==4)check(cardsAt(h,3,4,0)==1,"unselected third opponent bounced");
   System.out.println("PASS actual two distinct opponent targets return to hand "+n+" seats");
  }finally{NativeFfa.close(h);}
 }
 public static void main(String[] a)throws Exception{
  // IDs in order: enemy,call,sangan,witch,rota,double,heavy,trunade,swap,lord,waboku,negateAttack,sakuretsu,torrential,bottomless,trapHole,recruit,reincarnate,warriorReturn,penguin,searchTarget1,searchTarget2,dragon,attacker,recruitTarget,global,mst,draw,moon.
  if(a.length!=30)throw new IllegalArgumentException("private fixture plus 29 scenario/support IDs");
  Source src=new Source(Path.of(a[0]));int[] id=Arrays.stream(a).skip(1).mapToInt(Integer::parseInt).toArray();int fails=0;
  List<String> scenarios=List.of("enemy","call","sangan","witch","rota","double","heavy","trunade","swap","lord","waboku","negateAttack","sakuretsu","torrential","bottomless","trapHole","recruit","reincarnate","warriorReturn","penguin");
  for(int n:new int[]{3,4})for(String sc:scenarios)try{
   switch(sc){
    case "enemy":twoMode(src,n,id[0],false);twoMode(src,n,id[0],true);System.out.println("PASS actual both position and tribute-control modes "+n+" seats");break;
    case "call":linkedRevival(src,n,id[1],id[25],id[26]);break;
    case "sangan":graveSearch(src,n,id[2],id[20],id[25],"ATK-limited field-to-GY search");break;
    case "witch":graveSearch(src,n,id[3],id[21],id[25],"DEF-limited field-to-GY search");break;
    case "rota":deckSearch(src,n,id[4],id[21]);break;
    case "double":extraNormal(src,n,id[5]);break;
    case "heavy":spellField(src,n,id[6],id[27],false);break;
    case "trunade":spellField(src,n,id[7],id[27],true);break;
    case "swap":statSwap(src,n,id[8],id[23]);break;
    case "lord":targetProtection(src,n,id[9],id[22],id[5],id[28]);break;
    case "waboku":trapBattle(src,n,id[10],"protect",id[23],id[20]);break;
    case "negateAttack":trapBattle(src,n,id[11],"end",id[23],id[20]);break;
    case "sakuretsu":trapBattle(src,n,id[12],"destroy",id[23],id[20]);break;
    case "torrential":summonTrap(src,n,id[13],id[23],"global");break;
    case "bottomless":summonTrap(src,n,id[14],id[23],"banish");break;
    case "trapHole":summonTrap(src,n,id[15],id[23],"destroy");break;
    case "recruit":recruit(src,n,id[16],id[24],id[23]);break;
    case "reincarnate":recover(src,n,id[17],id[25],id[23],true);break;
    case "warriorReturn":recover(src,n,id[18],id[25],id[23],false);break;
    case "penguin":multiBounce(src,n,id[19]);break;
   }
  }catch(Throwable t){fails++;System.out.println("FAIL "+sc+" seats="+n+" "+t);t.printStackTrace(System.out);}
  if(fails>0)throw new AssertionError("failed cases="+fails);
 }
}
