// SPDX-License-Identifier: AGPL-3.0-or-later
package io.github.edo9300.edopro.ffa;

import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import java.io.*;
import java.util.*;
import java.security.SecureRandom;

/** Read-only indexes over a user's independently imported data. Nothing is downloaded. */
public final class AndroidCardSource implements NativeFfa.Source {
    private final Map<Integer,long[]> cards=new HashMap<>();
    private final Map<Integer,String> names=new HashMap<>();
    private final Map<Integer,String> descriptions=new HashMap<>();
    private final Map<Integer,File> pictures=new HashMap<>();
    private final Map<String,File> scripts=new HashMap<>();
    private final File root;
    private final SecureRandom random=new SecureRandom();
    public AndroidCardSource(File root) throws IOException {
        this.root=root.getCanonicalFile();
        // Stock expansions first; snapshot repository deltas override old data.
        List<File> dbs=new ArrayList<>();
        collect(new File(root,"expansions"),".cdb",dbs,3);
        collect(new File(root,"repositories"),".cdb",dbs,6);
        File base=new File(root,"cards.cdb");if(base.isFile())dbs.add(0,base);
        for(File db:dbs)load(db);
        // Locale overlay contains texts only; never read it as a second game database.
        List<File> locales=new ArrayList<>();collect(new File(root,"config/languages/Thai"),".cdb",locales,2);
        for(File f:locales)loadNamesOnly(f);
        // Only use images already present in the private imported snapshot.
        File picRoot=new File(root,"pics");
        File[] pics=picRoot.listFiles();
        if(pics!=null)for(File f:pics){
            String n=f.getName();
            if(!f.isFile()||!n.matches("[0-9]+\\.(?i:jpg|jpeg|png|webp)"))continue;
            try{pictures.putIfAbsent(Integer.parseInt(n.substring(0,n.lastIndexOf('.'))),f);}
            catch(NumberFormatException ignored){}
        }
        List<File> files=new ArrayList<>();
        collect(new File(root,"script"),".lua",files,6);
        collect(new File(root,"repositories"),".lua",files,8);
        for(File f:files)scripts.put(f.getName(),f);
        if(cards.isEmpty()||scripts.isEmpty())throw new IOException("ไม่พบฐานข้อมูลหรือ Lua Script ของเกม");
    }
    private void collect(File f,String extension,List<File> list,int depth) throws IOException {
        if(depth<0||!f.exists()||!f.getCanonicalPath().startsWith(root.getPath()+File.separator))return;
        if(f.isFile()){if(f.getName().toLowerCase(Locale.ROOT).endsWith(extension))list.add(f);return;}
        File[] children=f.listFiles();if(children==null)return;
        Arrays.sort(children,Comparator.comparing(File::getName));
        for(File c:children)if(!c.getName().startsWith("."))collect(c,extension,list,depth-1);
    }
    private void load(File f)throws IOException{
        // Thai expansions often contain stale datas; use those only as fallback; canonical english
        // card mechanics from newer databases are preferred. Names stay original.
        String lower=f.getName().toLowerCase(Locale.ROOT); boolean locale=lower.contains("th.")||lower.contains("th-");
        try(SQLiteDatabase db=SQLiteDatabase.openDatabase(f.getPath(),null,SQLiteDatabase.OPEN_READONLY|SQLiteDatabase.NO_LOCALIZED_COLLATORS)){
            try(Cursor has=db.rawQuery("SELECT name FROM sqlite_master WHERE type='table' AND name='datas'",null)){
                if(has.moveToFirst())try(Cursor c=db.rawQuery("SELECT id,alias,setcode,type,atk,def,level,race,attribute,ot FROM datas",null)){
                    while(c.moveToNext()){
                        int id=c.getInt(0);long[] d=new long[9];for(int i=0;i<9;i++)d[i]=c.getLong(i+1);
                        if(locale)cards.putIfAbsent(id,d);else cards.put(id,d);
                    }
                }
            }
            readNames(db);
        }catch(android.database.sqlite.SQLiteException e){throw new IOException("ฐานข้อมูลเปิดไม่ได้: "+f.getName(),e);}
    }
    private void loadNamesOnly(File f)throws IOException{
        try(SQLiteDatabase db=SQLiteDatabase.openDatabase(f.getPath(),null,SQLiteDatabase.OPEN_READONLY|SQLiteDatabase.NO_LOCALIZED_COLLATORS)){readNames(db);}
        catch(android.database.sqlite.SQLiteException e){throw new IOException("ภาษาไทยเปิดไม่ได้: "+f.getName(),e);}
    }
    private void readNames(SQLiteDatabase db){
        try(Cursor has=db.rawQuery("SELECT name FROM sqlite_master WHERE type='table' AND name='texts'",null)){
            if(has.moveToFirst())try(Cursor c=db.rawQuery("SELECT id,name,desc FROM texts",null)){
                while(c.moveToNext()){
                    names.put(c.getInt(0),c.getString(1));
                    if(!c.isNull(2))descriptions.put(c.getInt(0),c.getString(2));
                }
            }
        }
    }
    @Override public long[] readCard(int id){long[] d=cards.get(id);return d==null?null:Arrays.copyOf(d,8);}
    @Override public byte[] readScript(String name){
        if(name==null)return null;
        String simple=new File(name).getName();File f=scripts.get(simple);
        if(f==null || f.length()>8L*1024*1024)return null;
        try(InputStream in=new FileInputStream(f);ByteArrayOutputStream out=new ByteArrayOutputStream()){
            byte[] b=new byte[32768];int n;while((n=in.read(b))!=-1){if(out.size()+n>8*1024*1024)return null;out.write(b,0,n);}return out.toByteArray();
        }catch(IOException e){return null;}
    }
    public String name(int id){if(id<=0)return "การ์ดคว่ำ";String name=names.get(id);return name==null?"#"+id:name;}
    public String description(int id){
        if(id<=0)return "";
        String desc=descriptions.get(id);
        return desc==null||desc.trim().isEmpty()?"ไม่มีข้อความในข้อมูลที่นำเข้า":desc;
    }
    public File picture(int id){return id>0?pictures.get(id):null;}
    public boolean isMonster(int id){long[] d=cards.get(id);return d!=null&&(d[2]&1)!=0;}
    public boolean isPendulum(int id){long[] d=cards.get(id);return d!=null&&(d[2]&0x1000000L)!=0;}
    public File monsterSprite(int id){
        if(id<=0 || !isMonster(id))return null;
        File f=new File(root,"pics/sprites/"+id+".png");
        try{
            if(f.isFile()&&f.length()<=16L*1024*1024&&f.getCanonicalPath().startsWith(root.getPath()+File.separator))return f;
        }catch(IOException ignored){}
        return null;
    }
    public List<Integer> searchDeclarations(FfaPrompt prompt,String query,int limit){
        String q=query.trim().toLowerCase(Locale.ROOT);List<Integer> out=new ArrayList<>();
        for(int id:cards.keySet())if((q.isEmpty()||Integer.toString(id).contains(q)||name(id).toLowerCase(Locale.ROOT).contains(q))&&prompt.isDeclarable(id,cards.get(id)))out.add(id);
        out.sort(Comparator.comparing((Integer id)->name(id),String.CASE_INSENSITIVE_ORDER).thenComparingInt(id->id));
        return out.size()>limit?new ArrayList<>(out.subList(0,limit)):out;
    }
    public boolean showMonsterSprites(){return !new File(root,"config/monster2d.off").isFile();}

    public static final class Deck {
        public final int[] main,extra;
        Deck(int[] m,int[] e){main=m;extra=e;}
    }
    public Deck deck(File f)throws IOException{
        if(!f.getCanonicalPath().startsWith(new File(root,"deck").getCanonicalPath()+File.separator)||!f.isFile()||f.length()>1024*1024)
            throw new IOException("ไฟล์เด็คไม่ถูกต้อง");
        List<Integer> main=new ArrayList<>(),extra=new ArrayList<>(),side=new ArrayList<>();
        List<Integer> current=null;
        try(BufferedReader r=new BufferedReader(new InputStreamReader(new FileInputStream(f),"UTF-8"))){
            String l;while((l=r.readLine())!=null){
                l=l.trim();if(l.startsWith("\ufeff"))l=l.substring(1);
                if(l.equals("#main")){current=main;continue;}
                if(l.equals("#extra")){current=extra;continue;}
                if(l.equals("!side")){current=side;continue;}
                if(l.isEmpty()||l.startsWith("#")||l.startsWith("!"))continue;
                if(current==null||!l.matches("[0-9]{1,10}"))throw new IOException("รูปแบบเด็คไม่ถูกต้อง");
                int id;try{id=Integer.parseInt(l);}catch(NumberFormatException e){throw new IOException("รหัสเกินขอบเขต");}
                current.add(id);
            }
        }
        if(main.size()<40||main.size()>60||extra.size()>15||side.size()>15)throw new IOException("ขนาดเด็คต้องอยู่ในช่วง 40–60 / 0–15 / 0–15");
        Map<String,Integer> copies=new HashMap<>();
        for(List<Integer> list:Arrays.asList(main,extra,side))for(int id:list){
            long[] d=cards.get(id);if(d==null)throw new IOException("ไม่พบการ์ด "+id);
            long type=d[2];boolean extraType=(type&(0x40L|0x2000L|0x800000L|0x4000000L))!=0;
            if((type&0x4000L)!=0 || (d[8]&3)==0)throw new IOException("รุ่นทดลองรองรับเฉพาะการ์ด OCG/TCG ที่ไม่ใช่ Token: "+name(id));
            if((list==main&&extraType)||(list==extra&&!extraType))throw new IOException("การ์ดอยู่ผิดเด็ค: "+name(id));
            int canonical=d[0]>0?(int)d[0]:id;String key=name(canonical).toLowerCase(Locale.ROOT);
            int n=copies.getOrDefault(key,0)+1;copies.put(key,n);
            if(n>3)throw new IOException("การ์ดชื่อเดียวกันเกิน 3 ใบ: "+name(canonical));
        }
        Collections.shuffle(main, random);
        int[] m=new int[main.size()],e=new int[extra.size()];
        for(int i=0;i<m.length;i++)m[i]=main.get(i);for(int i=0;i<e.length;i++)e[i]=extra.get(i);
        return new Deck(m,e);
    }
}

