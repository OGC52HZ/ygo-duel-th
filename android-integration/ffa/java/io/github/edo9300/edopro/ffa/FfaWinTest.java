// SPDX-License-Identifier: AGPL-3.0-or-later
package io.github.edo9300.edopro.ffa;
import java.util.*;
import java.nio.charset.StandardCharsets;
public final class FfaWinTest {
 static NativeFfa.Source source=new NativeFfa.Source(){
  public long[] readCard(int id){return new long[]{0,0,17,8000,1000,4,1,1};}
  public byte[] readScript(String n){
   if(n.equals("constant.lua"))return "-- test fixture".getBytes(StandardCharsets.UTF_8);
   if(n.equals("utility.lua"))return "aux={}; function GetID() return self_table,self_code end".getBytes(StandardCharsets.UTF_8);
   return null;
  }
 };
 static void check(boolean x,String m){if(!x)throw new AssertionError(m);}
 static void play(int n){
  int[][] main=new int[n][40],extra=new int[n][0];for(int p=0;p<n;p++)for(int k=0;k<40;k++)main[p][k]=100000001+100*p+k;
  long h=NativeFfa.create(source,n,new long[]{1,2,3,4},main,extra);
  boolean summoned=false;int attacked=0;
  try{
   for(int i=0;i<280;i++){
    int[] s=NativeFfa.snapshot(h,0);check(s[9]==0,"fatal "+NativeFfa.error(h));
    if(s[7]<0){
      System.out.println("end n="+n+" winner="+s[3]+" alive="+s[4]+" attacks="+attacked);
      check(s[3]==0,"winner");check(attacked>=n-1,"attacked");check(s[4]==1,"alive mask");check(NativeFfa.prompt(h,0).length==0,"no prompt after win");System.out.println("PASS completed FFA with "+n+" seats and final winner");return;
    }
    check((s[4]&(1<<s[7]))!=0,"eliminated player cannot be prompted");
    var p=FfaPrompt.parse(NativeFfa.prompt(h,s[7]),s[10]);int choice=-1;
    if(p.kind==11){
      if(s[7]==0&&!summoned){for(int j=0;j<p.choices.size();j++)if(p.choices.get(j).label.equals("อัญเชิญปกติ")){choice=j;summoned=true;break;}}
      if(choice<0&&s[7]==0){for(int j=0;j<p.choices.size();j++)if(p.choices.get(j).label.equals("Battle Phase")){choice=j;break;}}
      if(choice<0)for(int j=0;j<p.choices.size();j++)if(p.choices.get(j).label.equals("End Phase")){choice=j;break;}
    }else if(p.kind==10){
      for(int j=0;j<p.choices.size();j++)if(p.choices.get(j).label.equals("โจมตี")){choice=j;attacked++;break;}
      if(choice<0)for(int j=0;j<p.choices.size();j++)if(p.choices.get(j).label.equals("End Phase")){choice=j;break;}
    }else if(p.kind==16){for(int j=0;j<p.choices.size();j++)if(p.choices.get(j).value==-1){choice=j;break;}}
    else if(p.kind==15){List<Integer> selected=new ArrayList<>();for(int z=0;z<p.min;z++)selected.add(z);NativeFfa.respond(h,s[7],s[6],p.response(selected));continue;}
    else if(p.kind==18||p.kind==19||p.kind==14||p.kind==13||p.kind==12)choice=0;
    if(choice<0){System.out.println("unsupported/wait kind "+p.kind+" choices "+p.choices.stream().map(c->c.label).toList());throw new AssertionError("test choice");}
    // Attack target prompts, only alive opponents.
    NativeFfa.respond(h,s[7],s[6],p.response(List.of(choice)));
   }throw new AssertionError("did not finish");
  }finally{NativeFfa.close(h);}
 }
 public static void main(String[] a){play(3);play(4);}
}
