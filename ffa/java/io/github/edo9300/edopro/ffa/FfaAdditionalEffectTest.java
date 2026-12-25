// SPDX-License-Identifier: AGPL-3.0-or-later
package io.github.edo9300.edopro.ffa;
import java.nio.file.Path;
import java.util.*;
import static io.github.edo9300.edopro.ffa.FfaActualEffectTest.*;

/** Generic host-only scenario runner; card IDs and source files supplied privately. */
public final class FfaAdditionalEffectTest {
 static final String FLIP="เปลี่ยนตำแหน่ง",SET_MON="เซ็ตมอนสเตอร์",SPECIAL="อัญเชิญพิเศษ";
 static class Events {boolean selected,triggered;}
 static int fieldCode(long h,int seat){int[] s=state(h,seat);int off=11+6*s[0];int cnt=s[off++];for(int i=0;i<cnt;i++,off+=8)if(s[off]==seat&&s[off+1]==4&&s[off+3]==1)return s[off+4];throw new AssertionError("no field monster");}
 static int exact(FfaPrompt p,int seat,int code){for(int i=0;i<p.choices.size();i++){var c=p.choices.get(i);if((seat<0||c.seat==seat)&&(code==0||c.code==code))return i;}return -1;}
 static Events settleUntil(long h,int stop,int trigger,int triggerSeat,int targetSeat,int targetCode){
  Events e=new Events();
  for(int k=0;k<250;k++){
   FfaPrompt p=prompt(h);if(p.kind==stop)return e;
   int i=-1;
   if(p.kind==16){
    if(trigger>0&&p.seat==triggerSeat){i=choice(p,"เชนเอฟเฟกต์",trigger);if(i>=0)e.triggered=true;}
    if(i<0)i=value(p,-1);
    if(i<0&&p.choices.size()==1&&p.seat==triggerSeat){i=0;e.triggered=true;}
   }else if(p.kind==12||p.kind==13){
    i=value(p,trigger>0&&p.seat==triggerSeat?1:0);
    if(trigger>0&&p.seat==triggerSeat)e.triggered=true;
   }else if(p.kind==15){
    i=exact(p,targetSeat,targetCode);
    check(i>=0&&p.min==1,"required selection absent "+describe(p));e.selected=true;
   }else if(p.kind==18||p.kind==19)i=0;
   else if(p.kind==14){
    i=0;
    if(targetSeat>=0)for(int j=0;j<p.choices.size();j++)if(p.choices.get(j).label.equals("ผู้เล่น "+(targetSeat+1))){i=j;break;}
   }
   check(i>=0,"unexpected prompt "+describe(p));choose(h,p,i);
  }throw new AssertionError("settle limit");
 }
 static void begin(long h,String label,int code){FfaPrompt p=prompt(h);int i=choice(p,label,code);check(i>=0,"command unavailable "+label+"/"+code+" "+describe(p));choose(h,p,i);}
 static long create(Source src,int[][] d){return NativeFfa.create(src,d.length,new long[]{1,2,3,4},d,new int[d.length][0]);}
 static void put(int[] d,int code,int a,int b){d[a]=code;d[b]=code;}
 static void search(Source src,int n,int monster,int searched){
  int[][] d=decks(src,n,monster,0,0,0);d[0][20]=searched;long h=create(src,d);
  try{int before=hand(h,0);check(cardsAt(h,0,2,searched)==0,"search fixture already in hand");
   begin(h,SUMMON,monster);Events e=settleUntil(h,11,monster,0,0,searched);
   check(e.triggered&&e.selected,"search trigger/selection missing");
   check(hand(h,0)==before&&cardsAt(h,0,2,searched)==1&&cardsAt(h,0,4,monster)==1,"normal summon search state incorrect");
   System.out.println("PASS actual normal summon search "+n+" seats");
  }finally{NativeFfa.close(h);}
 }
 static void flip(Source src,int n,int monster){
  long h=room(src,n,monster,0,0,0);
  try{command(h,SET_MON,monster,0);pass(h,1);
   for(int p=1;p<n;p++){command(h,SUMMON,0,p);pass(h,(p+1)%n);}
   int target=2,code=fieldCode(h,target);
   begin(h,FLIP,monster);Events e=settleUntil(h,11,monster,0,target,code);
   check(e.selected,"flip target selection missing");check(cardsAt(h,target,4,0)==0&&cardsAt(h,target,16,code)==1,"flip target not destroyed");
   for(int p=1;p<n;p++)if(p!=target)check(cardsAt(h,p,4,0)==1,"unselected monster destroyed");
   check(cardsAt(h,0,4,monster)==1,"flip monster absent");System.out.println("PASS actual flip nonadjacent destruction "+n+" seats");
  }finally{NativeFfa.close(h);}
 }
 static void revival(Source src,int n,int spell,int global){
  int[][] d=decks(src,n,spell,0,global,0);long h=create(src,d);
  try{for(int p=0;p<n;p++){command(h,SUMMON,0,p);pass(h,(p+1)%n);}
   int seat=2,code=fieldCode(h,seat);
   command(h,ACTIVATE,global,0);check(cardsAt(h,seat,16,code)==1,"target not in GY");
   begin(h,ACTIVATE,spell);Events e=settleUntil(h,11,0,0,seat,code);
   check(e.selected&&cardsAt(h,seat,16,code)==0&&cardsAt(h,0,4,code)==1,"GY revival target wrong");
   for(int p=1;p<n;p++)if(p!=seat)check(cardsAt(h,p,16,0)>=1,"unselected GY changed");
   System.out.println("PASS actual nonadjacent GY revival "+n+" seats");
  }finally{NativeFfa.close(h);}
 }
 static void modifier(Source src,int n,int spell){
  long h=room(src,n,spell,0,0,0);
  try{command(h,SUMMON,0,0);int a=monsterAtk(h,0);
   pass(h,1);for(int p=1;p<n;p++)pass(h,(p+1)%n);
   // Actual battle step: begin battle, activate the quick spell there, then verify temporary ATK.
   begin(h,"Battle Phase",0);settleUntil(h,10,0,0,0,0);
   begin(h,ACTIVATE,spell);settleUntil(h,10,0,0,0,fieldCode(h,0));
   check(monsterAtk(h,0)==a+700,"battle ATK delta wrong");
   FfaPrompt p=prompt(h);int i=choice(p,"End Phase",0);check(i>=0,"Battle End unavailable");choose(h,p,i);settleUntil(h,11,0,0,0,0);
   check(state(h,0)[1]==1&&monsterAtk(h,0)==a,"modifier did not expire");
   System.out.println("PASS actual battle modifier/expiry "+n+" seats");
  }finally{NativeFfa.close(h);}
 }
 static void negate(Source src,int n,int spell,int trap){
  int target=2;int[][] d=decks(src,n,spell,0,trap,target);long h=create(src,d);
  try{pass(h,1);for(int p=1;p<n;p++){if(p==target)command(h,SET,trap,p);pass(h,(p+1)%n);}
   int before=hand(h,0),lp=state(h,0)[11+6*target];
   begin(h,ACTIVATE,spell);Events e=settleUntil(h,11,trap,target,-1,0);
   check(e.triggered&&hand(h,0)==before-1,"negated draw unexpectedly resolved");
   check(state(h,0)[11+6*target]==lp/2&&cardsAt(h,0,16,spell)==1&&cardsAt(h,target,16,trap)==1,"negate cost/state mismatch");
   System.out.println("PASS actual nonadjacent counter-chain negate "+n+" seats");
  }finally{NativeFfa.close(h);}
 }
 static void opponentCondition(Source src,int n,int monster){
  long h=room(src,n,monster,0,0,0);
  try{pass(h,1);for(int p=1;p<n;p++){if(p==2)command(h,SUMMON,0,p);pass(h,(p+1)%n);}
   check(cardsAt(h,1,4,0)==0&&cardsAt(h,2,4,0)==1&&cardsAt(h,0,4,0)==0,"opponent fixture wrong");
   command(h,SPECIAL,monster,0);check(cardsAt(h,0,4,monster)==1,"opponent-conditioned summon failed");
   System.out.println("PASS actual nonadjacent opponent summon condition "+n+" seats");
  }finally{NativeFfa.close(h);}
 }
 static void tribute(Source src,int n,int monster){
  long h=room(src,n,monster,0,0,0);
  try{command(h,SUMMON,monster,0);pass(h,1);for(int p=1;p<n;p++){command(h,SUMMON,0,p);pass(h,(p+1)%n);}
   int target=2,code=fieldCode(h,target);
   begin(h,ACTIVATE,monster);Events e=settleUntil(h,11,0,0,target,code);
   check(e.selected&&cardsAt(h,0,4,monster)==0&&cardsAt(h,0,16,monster)==1,"tribute cost state wrong");
   check(cardsAt(h,target,4,0)==0&&cardsAt(h,target,16,code)==1,"nonadjacent destruction target wrong");
   for(int p=1;p<n;p++)if(p!=target)check(cardsAt(h,p,4,0)==1,"unselected destruction");
   System.out.println("PASS actual tribute cost/nonadjacent target "+n+" seats");
  }finally{NativeFfa.close(h);}
 }
 public static void main(String[] a)throws Exception{
  if(a.length!=11)throw new IllegalArgumentException("private-dir search-monster search-target flip revival global battle negate draw condition tribute IDs");
  Source src=new Source(Path.of(a[0]));int[] id=Arrays.stream(a).skip(1).mapToInt(Integer::parseInt).toArray();
  int failed=0;
  for(int n:new int[]{3,4}){
   for(String sc:new String[]{"search","flip","revival","modifier","negate","condition","tribute"}){
    try{switch(sc){case "search":search(src,n,id[0],id[1]);break;case "flip":flip(src,n,id[2]);break;case "revival":revival(src,n,id[3],id[4]);break;case "modifier":modifier(src,n,id[5]);break;case "negate":negate(src,n,id[7],id[6]);break;case "condition":opponentCondition(src,n,id[8]);break;case "tribute":tribute(src,n,id[9]);break;}}
    catch(Throwable t){failed++;System.out.println("FAIL "+sc+" seats="+n+" "+t);t.printStackTrace(System.out);}
   }
  }
  if(failed!=0)throw new AssertionError("failed scenarios="+failed);
 }
}
