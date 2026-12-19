// SPDX-License-Identifier: AGPL-3.0-or-later
package io.github.edo9300.edopro.ffa;

import android.app.Activity;
import android.app.AlertDialog;
import android.os.Bundle;
import android.graphics.Color;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.util.LruCache;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.view.Gravity;
import android.view.View;
import android.widget.*;
import java.io.File;
import java.security.SecureRandom;
import java.util.*;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * Real-core LOCAL test arena, not a production online mode.
 * A pass-device screen precedes every prompt; non-current hands never enter the UI.
 */
public final class FfaRoomActivity extends Activity {
    private static final int DARK=0xff08121c,PANEL=0xff142738,INK=0xffe6eef7,TEAL=0xff23c5c4,GOLD=0xffffcd62;
    private final LruCache<Integer,Bitmap> thumbnails=new LruCache<Integer,Bitmap>(8*1024*1024){
        @Override protected int sizeOf(Integer key,Bitmap b){return b.getAllocationByteCount();}
    };
    private final int[] colors={0xff24c7ad,0xff559bff,0xffefac46,0xffbd79eb};
    private final ExecutorService worker=Executors.newSingleThreadExecutor();
    private volatile long handle;
    private volatile boolean destroyed;
    private AndroidCardSource source;
    private int seats=3,activeViewer=-1;
    private int[] pendingState;
    private FfaPrompt prompt;
    private final LinkedHashSet<Integer> picked=new LinkedHashSet<>();
    private LinearLayout root,deckRows; private RadioGroup seatMode;
    private final Spinner[] deckChoices=new Spinner[4];
    private File[] deckFiles;
    @Override public void onCreate(Bundle state){
        super.onCreate(state);
        getWindow().addFlags(android.view.WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        showSetup();
    }
    private int dp(int n){return (int)(n*getResources().getDisplayMetrics().density+0.5f);}
    private LinearLayout linear(int orientation){LinearLayout l=new LinearLayout(this);l.setOrientation(orientation);l.setGravity(Gravity.CENTER_VERTICAL);return l;}
    private TextView text(String s,int size,int color){TextView v=new TextView(this);v.setText(s);v.setTextSize(size);v.setTextColor(color);v.setPadding(dp(5),dp(3),dp(5),dp(3));return v;}
    private GradientDrawable bg(int color,int stroke){GradientDrawable d=new GradientDrawable();d.setColor(color);d.setCornerRadius(dp(9));d.setStroke(dp(1),stroke);return d;}
    private Button button(String label,Runnable action){
        Button b=new Button(this);b.setText(label);b.setAllCaps(false);b.setTextColor(INK);b.setTextSize(14);
        b.setBackground(bg(PANEL,0xff34576e));b.setOnClickListener(v->action.run());
        LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-1,-2);p.setMargins(dp(5),dp(4),dp(5),dp(4));b.setLayoutParams(p);return b;
    }
    private void screen(String headline){screen(headline,false);}
    private void screen(String headline,boolean scroll){
        root=linear(LinearLayout.VERTICAL);root.setPadding(dp(12),dp(8),dp(12),dp(8));root.setBackgroundColor(DARK);
        TextView t=text(headline,20,TEAL);t.setTypeface(Typeface.DEFAULT,Typeface.BOLD);root.addView(t);if(scroll){ScrollView wrapper=new ScrollView(this);wrapper.addView(root);setContentView(wrapper);}else setContentView(root);
    }
    private void failure(Throwable e){
        screen("ห้องดวลทดลองหยุดทำงาน");
        root.addView(text("เอนจินหรือชนิดคำสั่งนี้ยังไม่รองรับ จึงหยุดการดวลโดยไม่เลือกคำตอบแทนผู้เล่น",15,INK));
        root.addView(text(e.getMessage()==null?e.getClass().getSimpleName():e.getMessage(),13,GOLD));
        root.addView(button("กลับเมนูทดลอง",()->{closeRoom();showSetup();}));
    }
    private void runWork(Work work,java.util.function.Consumer<Object> result){
        screen("กำลังประมวลผลจาก Core…");
        worker.submit(()->{try{
            Object v=work.call();
            if(!destroyed)runOnUiThread(()->{if(!destroyed)result.accept(v);});
        }catch(Throwable e){if(!destroyed)runOnUiThread(()->{if(!destroyed)failure(e);});}});
    }
    private interface Work { Object call() throws Exception; }
    private void showSetup(){
        screen("DM + GX DUEL • Free-for-All Lab",true);
        root.addView(text("ดวลเครื่องเดียวแบบส่งเครื่องให้ผู้เล่นถัดไป • 8,000 LP แยกฝ่าย • MR2020",14,INK));
        root.addView(text("รุ่นทดสอบ: ยังไม่รองรับออนไลน์ทุกเครือข่ายและการ์ดทุกเอฟเฟกต์",12,GOLD));
        seatMode=new RadioGroup(this);seatMode.setOrientation(RadioGroup.HORIZONTAL);
        for(int n=3;n<=4;n++){RadioButton b=new RadioButton(this);b.setText(n+" คน");b.setTextColor(INK);b.setId(n);seatMode.addView(b);}
        seatMode.check(seats);root.addView(seatMode);
        File directory=new File(getFilesDir(),"multiplayer_lab/deck");
        deckFiles=directory.listFiles(f->f.isFile()&&f.getName().toLowerCase(Locale.ROOT).endsWith(".ydk"));
        if(deckFiles==null||deckFiles.length==0){root.addView(text("ไม่มีเด็ค .ydk ในข้อมูล EDOPro ที่นำเข้า",16,GOLD));root.addView(button("ออก",this::finish));return;}
        Arrays.sort(deckFiles,Comparator.comparing(File::getName));
        String[] names=new String[deckFiles.length];for(int i=0;i<names.length;i++)names[i]=deckFiles[i].getName();
        deckRows=linear(LinearLayout.VERTICAL);root.addView(deckRows);
        for(int i=0;i<4;i++){
            LinearLayout row=linear(LinearLayout.HORIZONTAL);TextView label=text("ผู้เล่น "+(i+1),15,colors[i]);row.addView(label,new LinearLayout.LayoutParams(dp(100),-2));
            Spinner spinner=new Spinner(this);ArrayAdapter<String> a=new ArrayAdapter<>(this,android.R.layout.simple_spinner_dropdown_item,names);spinner.setAdapter(a);spinner.setBackground(bg(0xffb7c4d1,colors[i]));row.addView(spinner,new LinearLayout.LayoutParams(0,-2,1));
            deckChoices[i]=spinner;deckRows.addView(row);row.setVisibility(i<seats?View.VISIBLE:View.GONE);
        }
        seatMode.setOnCheckedChangeListener((group,id)->{seats=id;for(int i=0;i<4;i++)deckRows.getChildAt(i).setVisibility(i<seats?View.VISIBLE:View.GONE);});
        root.addView(button("เริ่มการดวลจริง",()->{
            final int n=seats;File[] chosen=new File[n];for(int i=0;i<n;i++)chosen[i]=deckFiles[deckChoices[i].getSelectedItemPosition()];
            runWork(()->{
                if(handle!=0){NativeFfa.close(handle);handle=0;}
                thumbnails.evictAll();
                source=new AndroidCardSource(new File(getFilesDir(),"multiplayer_lab"));
                int[][] main=new int[n][],extra=new int[n][];
                for(int i=0;i<n;i++){AndroidCardSource.Deck d=source.deck(chosen[i]);main[i]=d.main;extra[i]=d.extra;}
                long[] seed=new long[4];SecureRandom rng=new SecureRandom();for(int i=0;i<4;i++)seed[i]=rng.nextLong();
                handle=NativeFfa.create(source,n,seed,main,extra);
                return NativeFfa.snapshot(handle,0);
            },v->pass((int[])v));
        }));
        root.addView(button("กลับ",this::finish));
    }
    private void pass(int[] s){
        pendingState=s;prompt=null;picked.clear();activeViewer=-1;
        if(s[3]>=-1 && s[7]<0){screen("จบการดวล");root.addView(text(s[3]==-1?"ผลเสมอ":"ผู้เล่น "+(s[3]+1)+" ชนะ!",24,GOLD));root.addView(button("กลับ",()->{closeRoom();showSetup();}));return;}
        if(s[9]!=0||s[7]<0){failure(new IllegalStateException("Core ไม่พร้อมรับคำตอบ"));return;}
        final int viewer=s[7];
        screen("ส่งเครื่องให้ผู้เล่น "+(viewer+1));
        root.addView(text("เทิร์นของผู้เล่น "+(s[1]+1)+"  •  "+phase(s[2]),16,INK));
        addPublicSummary(s);
        root.addView(button("ผู้เล่น "+(viewer+1)+" ยืนยัน — แสดงมือของฉัน",()->runWork(()->{
            int[] x=NativeFfa.snapshot(handle,viewer);
            if(x[7]!=viewer||x[6]!=s[6])throw new IllegalStateException("คำสั่งหมดอายุ");
            return new Object[]{x,FfaPrompt.parse(NativeFfa.prompt(handle,viewer),x[10])};
        },v->{Object[] a=(Object[])v;pendingState=(int[])a[0];prompt=(FfaPrompt)a[1];activeViewer=viewer;renderBoard();})));
        root.addView(button("ยกเลิกการดวล",()->{closeRoom();showSetup();}));
    }
    private static String phase(int p){switch(p){case 1:return"Draw Phase";case 2:return"Standby Phase";case 4:return"Main Phase 1";case 8:return"Battle Start";case 16:return"Battle Step";case 32:return"Damage Step";case 64:return"Damage Calculation";case 128:return"Battle Phase";case 256:return"Main Phase 2";case 512:return"End Phase";default:return"Phase "+p;}}
    private void addPublicSummary(int[] s){
        LinearLayout row=linear(LinearLayout.HORIZONTAL);
        for(int p=0;p<s[0];p++){
            int i=11+6*p;LinearLayout panel=linear(LinearLayout.VERTICAL);panel.setBackground(bg(PANEL,colors[p]));
            panel.addView(text("ผู้เล่น "+(p+1)+(p==s[1]?" • เทิร์น":""),13,colors[p]));
            TextView lp=text("LP "+s[i],21,INK);lp.setTypeface(Typeface.DEFAULT,Typeface.BOLD);panel.addView(lp);
            panel.addView(text("เด็ค "+s[i+1]+" | มือ "+s[i+2]+" | สุสาน "+s[i+3],11,INK));
            LinearLayout.LayoutParams pp=new LinearLayout.LayoutParams(0,-2,1);pp.setMargins(dp(3),dp(3),dp(3),dp(3));row.addView(panel,pp);
        }
        root.addView(row);
    }
    // Limit imported image dimensions and thumbnail cache size. No network requests.
    private Bitmap thumbnail(int id,int target){
        if(id<=0)return null;
        if(target<=160){Bitmap cached=thumbnails.get(id);if(cached!=null)return cached;}
        File f=source.picture(id);
        if(f==null||f.length()>32L*1024*1024)return null;
        BitmapFactory.Options opts=new BitmapFactory.Options();opts.inJustDecodeBounds=true;
        BitmapFactory.decodeFile(f.getPath(),opts);
        if(opts.outWidth<=0||opts.outHeight<=0||opts.outWidth>12000||opts.outHeight>12000)return null;
        opts.inSampleSize=1;
        while(Math.max(opts.outWidth,opts.outHeight)/opts.inSampleSize>target*2)opts.inSampleSize*=2;
        opts.inJustDecodeBounds=false;
        opts.inPreferredConfig=Bitmap.Config.RGB_565;
        Bitmap img=BitmapFactory.decodeFile(f.getPath(),opts);
        if(img!=null&&target<=160)thumbnails.put(id,img);
        return img;
    }
    private void inspectCard(int id){
        if(id<=0)return; // never inspect an unknown/hidden opponent card
        LinearLayout panel=linear(LinearLayout.VERTICAL);
        panel.setPadding(dp(15),dp(8),dp(15),dp(8));
        panel.setBackgroundColor(Color.WHITE);
        Bitmap img=thumbnail(id,480);
        if(img!=null){
            ImageView picture=new ImageView(this);picture.setImageBitmap(img);
            picture.setScaleType(ImageView.ScaleType.FIT_CENTER);
            panel.addView(picture,new LinearLayout.LayoutParams(-1,dp(156)));
        }
        TextView desc=text(source.description(id),15,Color.DKGRAY);
        panel.addView(desc);
        ScrollView scroll=new ScrollView(this);scroll.addView(panel);
        new AlertDialog.Builder(this).setTitle(source.name(id)).setView(scroll).setPositiveButton("ปิด",null).show();
    }
    private View cardTile(String label,int id,int color,boolean occupied){
        LinearLayout tile=linear(LinearLayout.VERTICAL);tile.setGravity(Gravity.CENTER);
        tile.setBackground(bg(occupied?0xff2b4354:DARK,color));
        Bitmap img=thumbnail(id,128);
        if(img!=null){
            ImageView picture=new ImageView(this);picture.setScaleType(ImageView.ScaleType.FIT_CENTER);
            picture.setImageBitmap(img);tile.addView(picture,new LinearLayout.LayoutParams(-1,0,1));
        }
        TextView info=text(label,10,INK);info.setGravity(Gravity.CENTER);info.setMaxLines(img==null?3:1);
        tile.addView(info,new LinearLayout.LayoutParams(-1,img==null?-1:-2));
        if(id>0){tile.setContentDescription(source.name(id));tile.setOnClickListener(v->inspectCard(id));}
        return tile;
    }
    private void renderBoard(){
        final int[] s=pendingState;final int viewer=activeViewer;final FfaPrompt p=prompt;
        screen("ผู้เล่น "+(viewer+1)+"  •  "+phase(s[2]));
        addPublicSummary(s);
        LinearLayout split=linear(LinearLayout.HORIZONTAL);root.addView(split,new LinearLayout.LayoutParams(-1,0,1));
        ScrollView boardScroll=new ScrollView(this);LinearLayout board=linear(LinearLayout.VERTICAL);boardScroll.addView(board);
        split.addView(boardScroll,new LinearLayout.LayoutParams(0,-1,3));
        ScrollView choiceScroll=new ScrollView(this);LinearLayout commands=linear(LinearLayout.VERTICAL);choiceScroll.addView(commands);
        split.addView(choiceScroll,new LinearLayout.LayoutParams(0,-1,2));
        int countOffset=11+6*s[0];int count=s[countOffset];
        Map<Integer,int[]> slots=new HashMap<>();
        for(int k=0;k<count;k++){int o=countOffset+1+8*k;int[] a=Arrays.copyOfRange(s,o,o+8);slots.put((a[0]<<16)|(a[1]<<8)|a[2],a);}
        for(int seat=0;seat<s[0];seat++){
            LinearLayout area=linear(LinearLayout.VERTICAL);area.setBackground(bg(0xff102233,colors[seat]));
            TextView label=text("สนามผู้เล่น "+(seat+1)+(seat==viewer?" (คุณ)":""),12,colors[seat]);area.addView(label);
            for(int zone:new int[]{4,8}){
                LinearLayout row=linear(LinearLayout.HORIZONTAL);
                for(int k=0;k<(zone==4?7:8);k++){
                    int[] c=slots.get((seat<<16)|(zone<<8)|k);String name=c==null||c[3]==0?(zone==4?(k<5?"M"+(k+1):"EX"+(k-4)):(k<5?"S"+(k+1):"F/P")):source.name(c[4]);
                    if(c!=null&&c[3]!=0&&zone==4&&c[4]!=0)name+="\n"+c[6]+"/"+c[7];
                    int visibleId=c!=null&&c[3]!=0?c[4]:0;
                    View card=cardTile(name,visibleId,colors[seat],c!=null&&c[3]!=0);
                    LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(0,dp(70),1);lp.setMargins(dp(2),dp(2),dp(2),dp(2));row.addView(card,lp);
                }area.addView(row);
            }board.addView(area,new LinearLayout.LayoutParams(-1,-2));
        }
        board.addView(text("การ์ดในมือของคุณ",14,TEAL));
        HorizontalScrollView handScroll=new HorizontalScrollView(this);
        LinearLayout hand=linear(LinearLayout.HORIZONTAL);
        for(int k=0;k<s[13+6*viewer];k++){
            int[] c=slots.get((viewer<<16)|(2<<8)|k);
            if(c!=null&&c[3]!=0){
                View tile=cardTile(source.name(c[4]),c[4],colors[viewer],true);
                LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(dp(72),dp(94));lp.setMargins(dp(2),dp(2),dp(2),dp(2));hand.addView(tile,lp);
            }
        }
        handScroll.addView(hand);board.addView(handScroll);
        commands.addView(text(p.title,17,GOLD));
        for(int i=0;i<p.choices.size();i++){
            final int idx=i;FfaPrompt.Choice c=p.choices.get(i);
            String label=c.label+(c.code>0?" • "+source.name(c.code):"");
            if(p.mode==0){
                Button choice=button(label,()->respond(Collections.singletonList(idx)));
                if(c.code>0)choice.setOnLongClickListener(v->{inspectCard(c.code);return true;});
                commands.addView(choice);
            }
            else{
                CheckBox box=new CheckBox(this);box.setText(label);box.setTextColor(INK);box.setChecked(picked.contains(i));box.setOnCheckedChangeListener((v,on)->{if(on)picked.add(idx);else picked.remove(idx);});commands.addView(box);
            }
        }
        if(p.mode!=0){
            commands.addView(text("เลือก "+p.min+"–"+p.max+" รายการ",12,INK));
            commands.addView(button("ยืนยัน",()->respond(new ArrayList<>(picked))));
            if(p.cancel)commands.addView(button("ยกเลิก",()->respond(Collections.emptyList())));
        }
        commands.addView(button("ออกจากการดวลทดลอง",()->new AlertDialog.Builder(this).setMessage("ยืนยันออกจากการดวลนี้?")
            .setPositiveButton("ออก",(d,w)->{closeRoom();showSetup();}).setNegativeButton("เล่นต่อ",null).show()));
    }
    private void respond(List<Integer> list){
        final byte[] response;
        try{response=prompt.response(list);}catch(RuntimeException e){Toast.makeText(this,e.getMessage(),Toast.LENGTH_SHORT).show();return;}
        final int seq=pendingState[6],seat=activeViewer;
        runWork(()->{NativeFfa.respond(handle,seat,seq,response);return NativeFfa.snapshot(handle,0);},v->pass((int[])v));
    }
    private void closeRoom(){worker.submit(()->{long h=handle;handle=0;if(h!=0)NativeFfa.close(h);});}
    @Override protected void onDestroy(){destroyed=true;try{closeRoom();}finally{worker.shutdown();}super.onDestroy();}
}
