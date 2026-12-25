// SPDX-License-Identifier: AGPL-3.0-or-later
package io.github.edo9300.edopro.ffa;
import java.nio.file.Path;
import java.util.*;
import static io.github.edo9300.edopro.ffa.FfaActualEffectTest.*;

/** Extra Deck host proof runner; all fixture IDs supplied privately. */
public final class FfaExtraDeckTest {
 static final String SPECIAL="อัญเชิญพิเศษ";
 private static native int[] overlayCodes(long handle,int seat,int boss);
 static int choiceCode(FfaPrompt p,int code){for(int i=0;i<p.choices.size();i++)if(p.choices.get(i).code==code)return i;return -1;}
 static void put(int[] d,int code,int i,int j){d[i]=code;d[j]=code;}
 static void begin(long h,String label,int code){FfaPrompt p=prompt(h);int i=choice(p,label,code);check(i>=0,"missing command "+label+"/"+code+" "+describe(p));choose(h,p,i);}
 static void materialSettle(long h,int boss,int matA,int matB){
  Set<Integer> chose=new HashSet<>();
  for(int k=0;k<250;k++){
   FfaPrompt p=prompt(h);if(p.kind==11)return;
   int i=-1;List<Integer> picks=null;
   if(p.kind==16)i=value(p,-1);
   else if(p.kind==18||p.kind==19||p.kind==14)i=0;
   else if(p.kind==15||p.kind==20||p.kind==23){
    picks=new ArrayList<>();
    for(int code:new int[]{boss,matA,matB}){
     int j=choiceCode(p,code);if(j>=0&&!picks.contains(j)&&picks.size()<p.max)picks.add(j);
    }
    if(picks.size()>p.min&&p.min==1&&choiceCode(p,boss)>=0)picks=List.of(choiceCode(p,boss));
    check(picks.size()>=p.min&&picks.size()<=p.max,"material candidates mismatch "+describe(p)+" selected="+picks);
   }else if(p.kind==26){
    for(int code:new int[]{matA,matB,boss}){
     if(chose.contains(code))continue;int j=choiceCode(p,code);
     if(j>=0&&p.choices.get(j).label.equals("เลือก")){i=j;chose.add(code);break;}
    }
    if(i<0)i=value(p,-1);
   }
   if(picks!=null){int[] st=state(h,0);NativeFfa.respond(h,st[7],st[6],p.response(picks));}
   else{check(i>=0,"material prompt unsupported "+describe(p));choose(h,p,i);}
  }throw new AssertionError("material prompt limit");
 }
 static void checkCounts(int[][] main,int[][] extra){
  for(int p=0;p<main.length;p++){
   Map<Integer,Integer> m=new HashMap<>();
   for(int i:main[p])m.merge(i,1,Integer::sum);for(int i:extra[p])m.merge(i,1,Integer::sum);
   check(m.values().stream().allMatch(v->v<=3),"fixture >3 copies");
  }
 }
 static void fusion(Source src,int n,int spell,int boss,int a,int b){
  int[][] d=decks(src,n,spell,0,0,0);put(d[0],a,2,38);put(d[0],b,3,37);
  int[][] extra=new int[n][0];extra[0]=new int[]{boss};
  checkCounts(d,extra);long h=NativeFfa.create(src,n,new long[]{1,2,3,4},d,extra);
  try{check(cardsAt(h,0,2,a)>0&&cardsAt(h,0,2,b)>0,"fusion materials absent");
   begin(h,ACTIVATE,spell);materialSettle(h,boss,a,b);
   check(cardsAt(h,0,4,boss)==1&&cardsAt(h,0,16,a)==1&&cardsAt(h,0,16,b)==1&&cardsAt(h,0,16,spell)==1,"fusion material/result mismatch");
   System.out.println("PASS actual Fusion summon/materials "+n+" seats");
  }finally{NativeFfa.close(h);}
 }
 static void inherent(Source src,int n,String kind,int boss,int a,int b){
  int[][] d=decks(src,n,0,0,0,0);put(d[0],a,0,39);put(d[0],b,1,38);
  int[][] extra=new int[n][0];extra[0]=new int[]{boss};
  checkCounts(d,extra);long h=NativeFfa.create(src,n,new long[]{1,2,3,4},d,extra);
  try{command(h,SUMMON,a,0);pass(h,1);for(int p=1;p<n;p++)pass(h,(p+1)%n);
   command(h,SUMMON,b,0);check(cardsAt(h,0,4,a)==1&&cardsAt(h,0,4,b)==1,"materials not summoned");
   begin(h,SPECIAL,boss);materialSettle(h,boss,a,b);
   check(cardsAt(h,0,4,boss)==1&&cardsAt(h,0,4,a)==0&&cardsAt(h,0,4,b)==0,"Extra summon material/result mismatch");
   if(!kind.equals("Xyz"))check(cardsAt(h,0,16,a)==1&&cardsAt(h,0,16,b)==1,"materials not in GY");
   else {
    check(cardsAt(h,0,16,a)==0&&cardsAt(h,0,16,b)==0,"Xyz materials incorrectly in GY");
    int[] actual=overlayCodes(h,0,boss),expected={a,b};Arrays.sort(actual);Arrays.sort(expected);check(Arrays.equals(actual,expected),"Xyz exact attached material IDs mismatch");
   }
   System.out.println("PASS actual "+kind+" summon/materials "+n+" seats");
  }finally{NativeFfa.close(h);}
 }
 public static void main(String[] args)throws Exception{
  if(args.length!=11)throw new IllegalArgumentException("dir fusionSpell fusionBoss materialA materialB synchroBoss tuner nonTuner xyzBoss linkBoss level4Normal IDs");
  Source src=new Source(Path.of(args[0]));int[] id=Arrays.stream(args).skip(1).mapToInt(Integer::parseInt).toArray();int failures=0;
  for(int n:new int[]{3,4})for(String sc:new String[]{"Fusion","Synchro","Xyz","Link"})try{
   switch(sc){case "Fusion":fusion(src,n,id[0],id[1],id[2],id[3]);break;case "Synchro":inherent(src,n,sc,id[4],id[5],id[6]);break;case "Xyz":inherent(src,n,sc,id[7],id[9],src.normals[0]);break;case "Link":inherent(src,n,sc,id[8],id[9],src.normals[0]);break;}
  }catch(Throwable e){failures++;System.out.println("FAIL "+sc+" seats="+n+" "+e);e.printStackTrace(System.out);}
  if(failures>0)throw new AssertionError("failures="+failures);
 }
}
