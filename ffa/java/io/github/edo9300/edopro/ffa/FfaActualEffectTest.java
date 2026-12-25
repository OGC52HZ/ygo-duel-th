// SPDX-License-Identifier: AGPL-3.0-or-later
package io.github.edo9300.edopro.ffa;
import java.nio.file.*;
import java.util.*;
import java.io.*;

/** Host-only scenario runner. Card values and scripts are supplied privately at runtime. */
public final class FfaActualEffectTest {
 static final String ACTIVATE="ใช้เอฟเฟกต์", SUMMON="อัญเชิญปกติ", SET="เซ็ตเวท/กับดัก";
 static final class Source implements NativeFfa.Source {
  Map<Integer,long[]> cards=new HashMap<>(); Path scripts;
  int[] normals;
  Source(Path p)throws Exception{
   for(String l:Files.readAllLines(p.resolve("cards.tsv"))){String[] a=l.split("\\t");if(a.length!=9)throw new IOException("row");long[] v=new long[8];for(int i=0;i<8;i++)v[i]=Long.parseLong(a[i+1]);cards.put(Integer.parseInt(a[0]),v);}
   normals=Files.readAllLines(p.resolve("normals.tsv")).stream().mapToInt(Integer::parseInt).toArray();scripts=p.resolve("scripts");
  }
  public long[] readCard(int id){return cards.get(id);}
  public byte[] readScript(String n){
   if(!n.matches("[A-Za-z0-9_+.-]+[.]lua"))return null;
   Path p=scripts.resolve(n);try{return Files.isRegularFile(p)?Files.readAllBytes(p):null;}catch(IOException e){throw new UncheckedIOException(e);}
  }
 }
 static void check(boolean b,String msg){if(!b)throw new AssertionError(msg);}
 static int[] state(long h,int viewer){int[] s=NativeFfa.snapshot(h,viewer);check(s[9]==0,"native fatal "+NativeFfa.error(h));return s;}
 static FfaPrompt prompt(long h){int[] s=state(h,0);check(s[7]>=0,"no current prompt");return FfaPrompt.parse(NativeFfa.prompt(h,s[7]),s[10]);}
 static void choose(long h,FfaPrompt p,int i){int[] s=state(h,0);check(p.seat==s[7],"wrong prompt");NativeFfa.respond(h,s[7],s[6],p.response(List.of(i)));}
 static int choice(FfaPrompt p,String label,int code){for(int i=0;i<p.choices.size();i++){var c=p.choices.get(i);if(c.label.equals(label)&&(code==0||c.code==code))return i;}return -1;}
 static int value(FfaPrompt p,int v){for(int i=0;i<p.choices.size();i++)if(p.choices.get(i).value==v)return i;return -1;}
 static int ownCard(FfaPrompt p,int seat){for(int i=0;i<p.choices.size();i++)if(p.choices.get(i).seat==seat)return i;return -1;}
 static String describe(FfaPrompt p){return p.kind+" seat="+p.seat+" "+p.choices.stream().map(c->c.label+"/"+c.code+"/s"+c.seat).toList();}
 static void settle(long h,int selectSeat,boolean allowChain,int chainCode){
  for(int k=0;k<200;k++){
   FfaPrompt p=prompt(h);if(p.kind==11)return;
   int i=-1;
   if(p.kind==16){if(allowChain&&chainCode>0)i=choice(p,"เชนเอฟเฟกต์",chainCode);if(i<0)i=value(p,-1);}
   else if(p.kind==18||p.kind==19)i=0;
   else if(p.kind==15){i=ownCard(p,selectSeat);check(i>=0,"requested target seat not offered "+describe(p));check(p.min==1,"expected single selection");}
   else if(p.kind==14){i=0;for(int j=0;j<p.choices.size();j++)if(p.choices.get(j).label.equals("ผู้เล่น "+(selectSeat+1))){i=j;break;}}
   else if(p.kind==12||p.kind==13)i=value(p,0);
   check(i>=0,"unsupported prompt while settling "+describe(p));choose(h,p,i);
  }throw new AssertionError("settle limit");
 }
 static void command(long h,String label,int code,int target){FfaPrompt p=prompt(h);check(p.kind==11,"not main");int i=choice(p,label,code);check(i>=0,"command "+label+" "+code+" unavailable "+describe(p));choose(h,p,i);settle(h,target,false,0);}
 static int cardsAt(long h,int seat,int loc,int code){int[] s=state(h,seat);int off=11+6*s[0];int count=s[off++],ret=0;for(int i=0;i<count;i++,off+=8)if(s[off]==seat&&s[off+1]==loc&&s[off+3]==1&&(code==0||s[off+4]==code))ret++;return ret;}
 static int monsterAtk(long h,int seat){int[] s=state(h,seat);int off=11+6*s[0];int count=s[off++];for(int i=0;i<count;i++,off+=8)if(s[off]==seat&&s[off+1]==4&&s[off+3]==1)return s[off+6];throw new AssertionError("no monster");}
 static int hand(long h,int seat){return state(h,seat)[13+6*seat];}
 static void pass(long h,int next){command(h,"End Phase",0,next);check(state(h,0)[1]==next,"turn not passed");}
 static int[][] decks(Source src,int n,int effect,int owner,int extraEffect,int extraOwner){
  int[][] d=new int[n][40];
  for(int p=0;p<n;p++){
   for(int j=0;j<40;j++)d[p][j]=src.normals[j];
   // Same fixture main contains at most 3 copies of any ID. Deterministic
   // placement at both ends covers engine deck insertion order, no shuffle.
   if(effect>0&&p==owner){d[p][0]=effect;d[p][1]=effect;d[p][39]=effect;}
   if(extraEffect>0&&p==extraOwner){d[p][2]=extraEffect;d[p][38]=extraEffect;}
  }return d;
 }
 static long room(Source src,int n,int effect,int owner,int extra,int extraOwner){return NativeFfa.create(src,n,new long[]{1,2,3,4},decks(src,n,effect,owner,extra,extraOwner),new int[n][0]);}
 static void draw(Source src,int n,int spell){
  long h=room(src,n,spell,0,0,0);try{int before=hand(h,0);int[] other=new int[n];for(int p=1;p<n;p++)other[p]=hand(h,p);
   command(h,ACTIVATE,spell,0);check(hand(h,0)==before+1,"draw hand delta (one spell, two cards)");
   for(int p=1;p<n;p++)check(hand(h,p)==other[p],"opponent hand changed");
   check(cardsAt(h,0,16,spell)==1,"spell in grave");System.out.println("PASS actual self-draw "+n+" seats");}finally{NativeFfa.close(h);}
 }
 static void equip(Source src,int n,int spell,int boost){
  long h=room(src,n,spell,0,0,0);try{command(h,SUMMON,0,0);int old=monsterAtk(h,0);
   command(h,ACTIVATE,spell,0);check(monsterAtk(h,0)==old+boost,"equip boost mismatch");check(cardsAt(h,0,8,spell)==1,"equip remains");
   System.out.println("PASS actual self-modification "+n+" seats");}finally{NativeFfa.close(h);}
 }
 static void all(Source src,int n,int spell,boolean selfDestroyed){
  long h=room(src,n,spell,0,0,0);try{
   for(int p=0;p<n;p++){command(h,SUMMON,0,p);check(cardsAt(h,p,4,0)==1,"summon");pass(h,(p+1)%n);}
   command(h,ACTIVATE,spell,0);check(cardsAt(h,0,4,0)==(selfDestroyed?0:1),"own monster scope mismatch");
   for(int p=1;p<n;p++)check(cardsAt(h,p,4,0)==0&&cardsAt(h,p,16,0)==1,"opponent "+p+" not destroyed");
   System.out.println("PASS actual "+(selfDestroyed?"global all-player":"all-opponent")+" field effect "+n+" seats");}finally{NativeFfa.close(h);}
 }
 static void target(Source src,int n,int spell,int setSpell){
  int[][] d=decks(src,n,spell,0,0,0);
  for(int p=1;p<n;p++){d[p][0]=setSpell;d[p][39]=setSpell;}
  long h=NativeFfa.create(src,n,new long[]{1,2,3,4},d,new int[n][0]);try{
   pass(h,1);for(int p=1;p<n;p++){command(h,SET,setSpell,p);check(cardsAt(h,p,8,0)==1,"set");pass(h,(p+1)%n);}
   int selected=2;command(h,ACTIVATE,spell,selected);check(cardsAt(h,selected,8,0)==0&&cardsAt(h,selected,16,0)==1,"selected target not destroyed");
   for(int p=1;p<n;p++)if(p!=selected)check(cardsAt(h,p,8,0)==1,"unselected target destroyed");
   System.out.println("PASS actual single-opponent targeted selection "+n+" seats");}finally{NativeFfa.close(h);}
 }
 static void chain(Source src,int n,int destructive,int drawTrap){
  int target=2;int[][] d=decks(src,n,destructive,0,drawTrap,target);
  long h=NativeFfa.create(src,n,new long[]{1,2,3,4},d,new int[n][0]);try{
   pass(h,1);for(int p=1;p<n;p++){if(p==target)command(h,SET,drawTrap,p);pass(h,(p+1)%n);}
   int before=hand(h,target);
   FfaPrompt p=prompt(h);int activate=choice(p,ACTIVATE,destructive);check(activate>=0,"chain opener available");choose(h,p,activate);
   boolean chained=false,targeted=false;
   for(int k=0;k<200;k++){
    p=prompt(h);if(p.kind==11)break;int i=-1;
    if(p.kind==16){if(p.seat==target){i=choice(p,"เชนเอฟเฟกต์",drawTrap);if(i>=0)chained=true;}if(i<0)i=value(p,-1);}
    else if(p.kind==15){i=ownCard(p,target);check(i>=0,"selected chain target unavailable");targeted=true;}
    else if(p.kind==18||p.kind==19)i=0;
    else if(p.kind==14){i=0;for(int j=0;j<p.choices.size();j++)if(p.choices.get(j).label.equals("ผู้เล่น "+(target+1))){i=j;break;}}
    else if(p.kind==12||p.kind==13)i=value(p,0);
    check(i>=0,"chain prompt not supported "+describe(p));choose(h,p,i);
   }
   check(targeted&&chained,"did not observe actual selection and response chain");
   check(hand(h,target)==before+1,"actual opponent draw not resolved");
   check(cardsAt(h,target,16,drawTrap)==1&&cardsAt(h,0,16,destructive)==1,"both spells/trap go to grave");
   System.out.println("PASS actual remote seat chained draw/selection "+n+" seats");
  } finally{NativeFfa.close(h);}
 }
 public static void main(String[] args)throws Exception{
  if(args.length!=6&&args.length!=7)throw new IllegalArgumentException("private dir draw equip target global trap IDs [optional all-opponent test ID]");
  Source src=new Source(Path.of(args[0]));int draw=Integer.parseInt(args[1]),equip=Integer.parseInt(args[2]),target=Integer.parseInt(args[3]),global=Integer.parseInt(args[4]),trap=Integer.parseInt(args[5]);
  int failed=0;
  for(int n:new int[]{3,4}){
   for(String scenario:new String[]{"draw","equip","global","target","chain"})try{switch(scenario){case "draw":draw(src,n,draw);break;case "equip":equip(src,n,equip,1000);break;case "global":all(src,n,global,true);break;case "target":target(src,n,target,draw);break;case "chain":chain(src,n,target,trap);break;}}
   catch(Throwable t){failed++;System.out.println("FAIL "+scenario+" seats="+n+" "+t);t.printStackTrace(System.out);}
   if(args.length==7)try{all(src,n,Integer.parseInt(args[6]),false);}catch(Throwable t){failed++;System.out.println("FAIL optional all-opponent seats="+n+" "+t);t.printStackTrace(System.out);}
  }
  if(failed!=0)throw new AssertionError("failed scenarios="+failed);
 }
}
