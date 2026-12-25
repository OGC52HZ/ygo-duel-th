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
    // 0 direct; 1 card list; 2 place; 3 mask; 4 sort; 5 counters; 6 sum; 7 declaration
    public int mode=0;
    public int target=0,counterType=0;
    public boolean atLeast=false;
    public final List<Choice> mandatory=new ArrayList<>();
    private long[] declaration=new long[0];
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
    private static Choice sumChoice(ByteBuffer r,String label){
        int code=r.getInt(),seat=u(r),loc=u(r),seq=r.getInt();r.getInt();
        int val=r.getInt();return new Choice(label+" ("+sumValues(val)+")",code,seat,loc,seq,val,null);
    }
    private static String sumValues(int v){int a=v&65535,b=v>>16;return b>0&&b!=a?a+" / "+b:Integer.toString(a);}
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
                p.title=p.kind==143?"ประกาศตัวเลข":"เลือกตัวเลือก";int n=u(r);
                for(int i=0;i<n;i++){long x=r.getLong();String label=p.kind==143?Long.toUnsignedString(x):(x&0xffff0000L)==0xffff0000L||(x&0xffff0000L)==0xfffe0000L?"ผู้เล่น "+((x&255)+1):"ตัวเลือก "+Long.toUnsignedString(x);p.direct(label,i);}break;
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
            case 22:{
                p.title="เลือกจำนวนเคาน์เตอร์";p.mode=5;
                p.counterType=Short.toUnsignedInt(r.getShort());p.target=Short.toUnsignedInt(r.getShort());
                int n=count(r);for(int i=0;i<n;i++){int code=r.getInt(),seat=u(r),loc=u(r),seq=u(r),avail=Short.toUnsignedInt(r.getShort());p.choice("เคาน์เตอร์ "+avail,code,seat,loc,seq,avail,null);}
                break;
            }
            case 23:{
                p.mode=6;int type=u(r);if(type>1)throw new IllegalArgumentException("โหมดผลรวมไม่ถูกต้อง");
                p.atLeast=type==1;p.target=r.getInt();if(p.target<0||p.target>65535)throw new IllegalArgumentException("ผลรวมไม่ถูกต้อง");
                p.min=count(r);p.max=count(r);p.title="เลือกวัตถุดิบตามผลรวม "+(p.atLeast?"อย่างน้อย ":"")+p.target;
                int n=count(r);for(int i=0;i<n;i++)p.mandatory.add(sumChoice(r,"บังคับเลือก"));
                n=count(r);for(int i=0;i<n;i++)p.choices.add(sumChoice(r,"เลือกวัตถุดิบ"));break;
            }
            case 132:{
                p.title="เป่ายิงฉุบ";p.direct("กรรไกร",1);p.direct("ค้อน",2);p.direct("กระดาษ",3);break;
            }
            case 142:{
                p.title="ประกาศชื่อการ์ด";p.mode=7;int n=u(r);
                p.declaration=new long[n];for(int i=0;i<n;i++)p.declaration[i]=r.getLong();break;
            }
            case 140:case 141:{
                p.title=p.kind==140?"เลือกเผ่า":"เลือกธาตุ";p.mode=3;p.min=p.max=u(r);p.mask=p.kind==140?r.getLong():Integer.toUnsignedLong(r.getInt());
                String[] labels=p.kind==140?new String[]{"นักรบ","จอมเวท","เทพธิดา","ปีศาจ","ซอมบี้","เครื่องจักร","สัตว์น้ำ","เปลวไฟ","หิน","สัตว์ปีก","พืช","แมลง","สายฟ้า","มังกร","สัตว์ป่า","นักรบสัตว์","ไดโนเสาร์","ปลา","อสรพิษทะเล","สัตว์เลื้อยคลาน","พลังจิต","เทพ","เทพผู้สร้าง","มังกรมายา","ไซเบิร์ส","มายา","ไซบอร์ก","อัศวินเวทมนตร์","มังกรชั้นสูง","โอเมกาไซคิก","นักรบสวรรค์","กาแล็กซี"}:new String[]{"ดิน","น้ำ","ไฟ","ลม","แสง","มืด","เทพ"};
                for(int i=0;i<64;i++)if((p.mask&(1L<<i))!=0)p.choice(i<labels.length?labels[i]:"รหัส "+Long.toUnsignedString(1L<<i),0,-1,0,0,i,null);break;
            }
            case 21:case 25:{
                p.title="เลือกตามลำดับ";p.mode=4;p.min=p.max=count(r);
                for(int i=0;i<p.max;i++){int c=r.getInt(),side=u(r),loc=r.getInt(),seq=r.getInt();p.choice("จัดลำดับ",c,side,loc,seq,i,null);}break;
            }
            default:throw new UnsupportedOperationException("ยังไม่รองรับคำสั่ง Core "+p.kind+" — หยุดการดวลโดยไม่ส่งคำสั่งแทนผู้เล่น");
        }
        if(r.hasRemaining())throw new IllegalArgumentException("ข้อมูลคำสั่งไม่ตรงกับ engine รุ่นที่รองรับ ("+p.kind+")");
        if(p.choices.isEmpty()&&!p.cancel&&p.mode!=7&&p.mode!=6&&!(p.mode==5&&p.target==0))throw new IllegalArgumentException("ไม่มีตัวเลือกที่รองรับ");
        return p;
    }
    public byte[] response(List<Integer> picked){
        if(picked==null)throw new IllegalArgumentException();
        if(mode==5){
            if(picked.size()!=choices.size())throw new IllegalArgumentException("โปรดระบุจำนวนทุกการ์ด");
            ByteBuffer out=ByteBuffer.allocate(2*picked.size()).order(ByteOrder.LITTLE_ENDIAN);int total=0;
            for(int i=0;i<picked.size();i++){Integer v=picked.get(i);if(v==null||v<0||v>Math.min(32767,choices.get(i).value))throw new IllegalArgumentException("จำนวนเคาน์เตอร์ไม่ถูกต้อง");total+=v;out.putShort((short)(int)v);}
            if(total!=target)throw new IllegalArgumentException("ต้องเลือกเคาน์เตอร์ให้ครบ "+target);return out.array();
        }
        if(mode==7){if(picked.size()!=1||picked.get(0)==null||picked.get(0)<=0)throw new IllegalArgumentException("เลือกชื่อการ์ดหนึ่งใบ");return le(picked.get(0));}
        if(picked.isEmpty()&&cancel)return le(-1);
        if(mode==0){if(picked.size()!=1)throw new IllegalArgumentException("เลือกหนึ่งรายการ");return choices.get(picked.get(0)).response.clone();}
        Set<Integer> unique=new HashSet<>(picked);
        if(unique.size()!=picked.size()||picked.stream().anyMatch(i->i==null||i<0||i>=choices.size()))throw new IllegalArgumentException("ตัวเลือกซ้ำ/ผิด");
        int selected=picked.size();
        if(mode==6){
            if(!validSum(picked))throw new IllegalArgumentException("ผลรวมหรือจำนวนวัตถุดิบไม่ตรงเงื่อนไข");
            int[] out=new int[2+selected];out[1]=selected;for(int i=0;i<selected;i++)out[i+2]=picked.get(i);return le(out);
        }
        int needed=weighted?picked.stream().mapToInt(i->choices.get(i).value).sum():selected;
        if(needed<min||selected>max)throw new IllegalArgumentException("จำนวนที่เลือกไม่ถูกต้อง");
        if(mode==1){int[] r=new int[2+selected];r[0]=0;r[1]=selected;for(int i=0;i<selected;i++)r[2+i]=picked.get(i);return le(r);}
        if(mode==2){ByteBuffer r=ByteBuffer.allocate(selected*3);for(int i:picked)r.put(choices.get(i).response);return r.array();}
        if(mode==3){long x=0;for(int i:picked)x|=1L<<choices.get(i).value;return kind==140?ByteBuffer.allocate(8).order(ByteOrder.LITTLE_ENDIAN).putLong(x).array():le((int)x);}
        if(mode==4){byte[] x=new byte[selected];for(int i=0;i<selected;i++)x[picked.get(i)]=(byte)i;return x;}
        throw new IllegalArgumentException("unsupported response mode");
    }

    private boolean validSum(List<Integer> picked){
        List<Integer> values=new ArrayList<>();for(Choice c:mandatory)values.add(c.value);
        for(int i:picked)values.add(choices.get(i).value);
        if(values.isEmpty())return false;
        if(atLeast){
            long minSum=0,maxSum=0,smallest=Long.MAX_VALUE;
            for(int v:values){int a=v&65535,b=v>>16;int m=b!=0&&b<a?b:a;minSum+=m;maxSum+=Math.max(a,b);smallest=Math.min(smallest,m);}
            return maxSum>=target&&minSum-smallest<target;
        }
        if(picked.size()<min||picked.size()>max||target==0)return false;
        // Match Core's recursion: positive remainder is required before each nonfinal term.
        BitSet remainder=new BitSet(target+1);remainder.set(target);
        for(int j=0;j<values.size();j++){
            int v=values.get(j),a=v&65535,b=v>>16;boolean last=j==values.size()-1;
            BitSet next=new BitSet(target+1);
            for(int i=remainder.nextSetBit(1);i>=0;i=remainder.nextSetBit(i+1)){
                if(last){if(i==a||i==b)next.set(0);}
                else{if(i>a)next.set(i-a);if(b>0&&i>b)next.set(i-b);}
            }
            remainder=next;if(remainder.isEmpty())return false;
        }
        return remainder.get(0);
    }
    /** Same postfix filter opcodes as the pinned OCGCore's is_declarable. */
    public boolean isDeclarable(int id,long[] d){
        if(mode!=7||id<=0||d==null||d.length<8)return false;
        long[] st=new long[declaration.length+1];int n=0;boolean aliases=false,tokens=false;
        for(long c:declaration){
            switch((int)(c>>>32)){
                case 0x40000000:case 0x40000001:case 0x40000002:case 0x40000003:
                case 0x40000004:case 0x40000005:case 0x40000008:case 0x40000009:
                case 0x40000011:case 0x40000012:case 0x40000013:{
                    if((int)c!=0){st[n++]=c;break;}if(n<2)break;
                    long b=st[--n],a=st[n-1];switch((int)(c>>>32)){
                        case 0x40000000:st[n-1]=a+b;break;case 0x40000001:st[n-1]=a-b;break;
                        case 0x40000002:st[n-1]=a*b;break;case 0x40000003:if(b==0)return false;st[n-1]=a/b;break;
                        case 0x40000004:st[n-1]=a!=0&&b!=0?1:0;break;case 0x40000005:st[n-1]=a!=0||b!=0?1:0;break;
                        case 0x40000008:st[n-1]=a&b;break;case 0x40000009:st[n-1]=a|b;break;case 0x40000011:st[n-1]=a^b;break;
                        case 0x40000012:if(b<0||b>63)return false;st[n-1]=a<<b;break;case 0x40000013:if(b<0||b>63)return false;st[n-1]=a>>b;break;
                    }break;
                }
                case 0x40000006:case 0x40000007:case 0x40000010:case 0x40000100:case 0x40000101:case 0x40000102:case 0x40000103:case 0x40000104:{
                    if((int)c!=0){st[n++]=c;break;}if(n<1)break;long a=st[n-1];switch((int)(c>>>32)){
                        case 0x40000006:st[n-1]=-a;break;case 0x40000007:st[n-1]=a==0?1:0;break;
                        case 0x40000010:st[n-1]=~a;break;case 0x40000100:st[n-1]=(int)a==id?1:0;break;
                        case 0x40000102:st[n-1]=d[2]&a;break;case 0x40000103:st[n-1]=d[6]&a;break;case 0x40000104:st[n-1]=d[7]&a;break;
                        case 0x40000101:{st[n-1]=0;int wanted=(int)a,sub=wanted&0xf000;for(long codes=d[1];codes!=0;codes>>>=16){int sc=(int)codes&65535;if((sc&4095)==(wanted&4095)&&(sc&0xf000&sub)==sub){st[n-1]=1;break;}}break;}
                    }break;
                }
                case 0x40000014:if((int)c==0)aliases=true;else st[n++]=c;break;
                case 0x40000015:if((int)c==0)tokens=true;else st[n++]=c;break;
                case 0x40000105:st[n++]=(int)c==0?id:c;break;
                case 0x40000107:st[n++]=(int)c==0?d[2]:c;break;
                case 0x40000108:st[n++]=(int)c==0?d[6]:c;break;
                case 0x40000109:st[n++]=(int)c==0?d[7]:c;break;
                default:st[n++]=c;break;
            }
        }
        return n==1&&st[0]!=0&&(id==78734254||id==13857930||((aliases||d[0]==0)&&(tokens||(d[2]&0x4001)!=0x4001)));
    }
}
