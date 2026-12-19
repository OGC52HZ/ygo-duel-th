// SPDX-License-Identifier: AGPL-3.0-or-later
package io.github.edo9300.edopro.ffa;
import java.nio.*;
import java.util.*;

/** Translates real native engine response prompts to bounded typed selections.
 * Unsupported messages stop the room rather than silently invent an answer. */
public final class FfaPrompt {
    public static final class Choice {
        public final String label; public final int code,seat,loc,seq,value; public final byte[] response;
        Choice(String l,int c,int p,int z,int s,int v,byte[] r){label=l;code=c;seat=p;loc=z;seq=s;value=v;response=r;}
    }
    public final int kind,seat;
    public String title;
    public final List<Choice> choices=new ArrayList<>();
    public int min=1,max=1; public boolean cancel=false,weighted=false;
    // selection mode: 0 direct answer; 1 card list; 2 place triples; 3 bit mask; 4 sort; 5 counter
    public int mode=0;
    public long mask;
    private FfaPrompt(int k,int s){kind=k;seat=s;title="เลือกคำสั่ง";}
    private static int u(ByteBuffer r){return Byte.toUnsignedInt(r.get());}
    private static int count(ByteBuffer r){int n=r.getInt();if(n<0||n>512)throw new IllegalArgumentException("จำนวนตัวเลือกไม่ถูกต้อง");return n;}
    private static byte[] le(int... v){ByteBuffer r=ByteBuffer.allocate(4*v.length).order(ByteOrder.LITTLE_ENDIAN);for(int x:v)r.putInt(x);return r.array();}
    private void choice(String label,int code,int p,int loc,int seq,int val,byte[] response){choices.add(new Choice(label,code,p,loc,seq,val,response));}
    private void direct(String s,int value){choice(s,0,-1,0,0,value,le(value));}
    private void cardList(ByteBuffer r,int n,boolean tribute){for(int k=0;k<n;k++){
        int code=r.getInt(),p=u(r),loc=u(r),seq=r.getInt(),val=tribute?u(r):r.getInt();
        choice("เลือก",code,p,loc,seq,tribute?val:k,null);
    }}
    public static FfaPrompt parse(byte[] b,int placeSeat){
        if(b.length<2||b.length>65536)throw new IllegalArgumentException("ข้อมูลคำสั่งผิดพลาด");
        ByteBuffer r=ByteBuffer.wrap(b).order(ByteOrder.LITTLE_ENDIAN);
        FfaPrompt p=new FfaPrompt(u(r),u(r));
        switch(p.kind){
            case 11: {
                String[] names={"อัญเชิญปกติ","อัญเชิญพิเศษ","เปลี่ยนตำแหน่ง","เซ็ตมอนสเตอร์","เซ็ตเวท/กับดัก","ใช้เอฟเฟกต์"};
                p.title="Main Phase — เลือกคำสั่ง";
                for(int j=0;j<6;j++) {
                    int n=count(r);for(int i=0;i<n;i++){
                        int code=r.getInt(),side=u(r),loc=u(r),seq=j==2?u(r):r.getInt();
                        if(j==5){r.getLong();u(r);}
                        p.choice(names[j],code,side,loc,seq,i,le((i<<16)|j));
                    }
                }
                if(u(r)!=0)p.direct("Battle Phase",6);if(u(r)!=0)p.direct("End Phase",7);if(u(r)!=0)p.direct("สับการ์ดในมือ",8);break;
            }
            case 10:{
                p.title="Battle Phase — เลือกคำสั่ง";
                int n=count(r);for(int i=0;i<n;i++){int code=r.getInt(),side=u(r),loc=u(r),seq=r.getInt();r.getLong();u(r);p.choice("ใช้เอฟเฟกต์",code,side,loc,seq,i,le(i<<16));}
                n=count(r);for(int i=0;i<n;i++){int code=r.getInt(),side=u(r),loc=u(r),seq=u(r);u(r);p.choice("โจมตี",code,side,loc,seq,i,le((i<<16)|1));}
                if(u(r)!=0)p.direct("Main Phase 2",2);if(u(r)!=0)p.direct("End Phase",3);break;
            }
            case 12:case 13:{
                p.title="ต้องการใช้เอฟเฟกต์หรือไม่";
                int code=0,side=-1,loc=0,seq=0;
                if(p.kind==12){code=r.getInt();side=u(r);loc=u(r);seq=r.getInt();r.getInt();}
                long desc=r.getLong();p.choice("ใช่ (เอฟเฟกต์ "+Long.toUnsignedString(desc)+")",code,side,loc,seq,1,le(1));p.direct("ไม่",0);break;
            }
            case 14:case 143:{
                p.title="เลือกตัวเลือก";int n=u(r);
                for(int i=0;i<n;i++){long x=r.getLong();String label=(x&0xffff0000L)==0xffff0000L||(x&0xffff0000L)==0xfffe0000L?"ผู้เล่น "+((x&255)+1):"ตัวเลือก "+Long.toUnsignedString(x);p.direct(label,i);}break;
            }
            case 15:case 20:{
                p.title=p.kind==20?"เลือกตัวบูชายัญ":"เลือกการ์ด";p.mode=1;p.cancel=u(r)!=0;p.min=count(r);p.max=count(r);p.weighted=p.kind==20;
                p.cardList(r,count(r),p.weighted);break;
            }
            case 16:{
                p.title="ตอบสนอง Chain";u(r);boolean forced=u(r)!=0;r.getInt();r.getInt();
                int n=count(r);for(int i=0;i<n;i++){int code=r.getInt(),side=u(r),loc=u(r),seq=r.getInt();r.getInt();r.getLong();u(r);p.choice("เชนเอฟเฟกต์",code,side,loc,seq,i,le(i));}
                if(!forced)p.direct("ไม่เชน",-1);break;
            }
            case 18:case 24:{
                p.title="เลือกช่องบนสนาม";p.mode=2;p.min=p.max=u(r);int blocked=r.getInt();
                for(int side=0;side<2;side++){
                    int who=side==0?p.seat:placeSeat;if(who<0||(side==1&&who==p.seat))continue;
                    for(int z=0;z<2;z++)for(int i=0;i<(z==0?7:8);i++){
                        int shift=side*16+z*8+i;if((blocked&(1<<shift))==0)p.choice("ผู้เล่น "+(who+1)+" "+(z==0?"มอนสเตอร์ ":"เวท/กับดัก ")+(i+1),0,who,z==0?4:8,i,0,new byte[]{(byte)who,(byte)(z==0?4:8),(byte)i});
                    }
                }break;
            }
            case 19:{
                p.title="เลือกตำแหน่ง";int c=r.getInt(),mask=u(r);String[] names={"หงายโจมตี","คว่ำโจมตี","หงายป้องกัน","คว่ำป้องกัน"};
                for(int i=0;i<4;i++)if((mask&(1<<i))!=0)p.choice(names[i],c,-1,0,0,1<<i,le(1<<i));break;
            }
            case 26:{
                p.title="เลือก/ยกเลิกการ์ด";boolean finish=u(r)!=0,can=u(r)!=0;r.getInt();r.getInt();int a=count(r);
                for(int j=0;j<2;j++){int n=j==0?a:count(r);for(int i=0;i<n;i++){int c=r.getInt(),side=u(r),loc=u(r),seq=r.getInt();r.getInt();p.choice(j==0?"เลือก":"ยกเลิก",c,side,loc,seq,0,le(1,(j==0?0:a)+i));}}
                if(finish||can)p.direct("เสร็จสิ้น / ยกเลิก",-1);break;
            }
            case 140:case 141:{
                p.title=p.kind==140?"เลือกเผ่า":"เลือกธาตุ";p.mode=3;p.min=p.max=u(r);p.mask=p.kind==140?r.getLong():Integer.toUnsignedLong(r.getInt());
                for(int i=0;i<64;i++)if((p.mask&(1L<<i))!=0)p.choice("รหัส "+Long.toUnsignedString(1L<<i),0,-1,0,0,i,null);break;
            }
            case 21:case 25:{
                p.title="เลือกตามลำดับ";p.mode=4;p.min=p.max=count(r);
                for(int i=0;i<p.max;i++){int c=r.getInt(),side=u(r),loc=r.getInt(),seq=r.getInt();p.choice("จัดลำดับ",c,side,loc,seq,i,null);}break;
            }
            default:throw new UnsupportedOperationException("ยังไม่รองรับคำสั่ง Core "+p.kind+" — หยุดการดวลโดยไม่ส่งคำสั่งแทนผู้เล่น");
        }
        if(r.hasRemaining())throw new IllegalArgumentException("ข้อมูลคำสั่งไม่ตรงกับ engine รุ่นที่รองรับ ("+p.kind+")");
        if(p.choices.isEmpty()&&!p.cancel)throw new IllegalArgumentException("ไม่มีตัวเลือกที่รองรับ");
        return p;
    }
    public byte[] response(List<Integer> picked){
        if(picked==null)throw new IllegalArgumentException();
        if(picked.isEmpty()&&cancel)return le(-1);
        if(mode==0){if(picked.size()!=1)throw new IllegalArgumentException("เลือกหนึ่งรายการ");return choices.get(picked.get(0)).response.clone();}
        Set<Integer> unique=new HashSet<>(picked);
        if(unique.size()!=picked.size()||picked.stream().anyMatch(i->i<0||i>=choices.size()))throw new IllegalArgumentException("ตัวเลือกซ้ำ/ผิด");
        int selected=picked.size();
        int needed=weighted?picked.stream().mapToInt(i->choices.get(i).value).sum():selected;
        if(needed<min||selected>max)throw new IllegalArgumentException("จำนวนที่เลือกไม่ถูกต้อง");
        if(mode==1){int[] r=new int[2+selected];r[0]=0;r[1]=selected;for(int i=0;i<selected;i++)r[2+i]=picked.get(i);return le(r);}
        if(mode==2){ByteBuffer r=ByteBuffer.allocate(selected*3);for(int i:picked)r.put(choices.get(i).response);return r.array();}
        if(mode==3){long x=0;for(int i:picked)x|=1L<<choices.get(i).value;return kind==140?ByteBuffer.allocate(8).order(ByteOrder.LITTLE_ENDIAN).putLong(x).array():le((int)x);}
        if(mode==4){byte[] x=new byte[selected];for(int i=0;i<selected;i++)x[picked.get(i)]=(byte)i;return x;}
        throw new IllegalArgumentException("unsupported response mode");
    }
}
