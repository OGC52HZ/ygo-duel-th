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
import java.net.*;
import android.os.Handler;
import android.os.Looper;
import android.text.InputType;
import android.content.ClipData;
import android.content.ClipboardManager;
import java.security.SecureRandom;
import java.util.*;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * Isolated 2D FFA arena. Local pass-device or host-authoritative direct TLS room.
 * Legacy duel client, data and its modes remain separate.
 */
public final class FfaRoomActivity extends Activity {
    private static final int DARK=0xff08121c,PANEL=0xff142738,INK=0xffe6eef7,TEAL=0xff23c5c4,GOLD=0xffffcd62;
    private final LruCache<Integer,Bitmap> thumbnails=new LruCache<Integer,Bitmap>(8*1024*1024){
        @Override protected int sizeOf(Integer key,Bitmap b){return b.getAllocationByteCount();}
    };
    private final LruCache<Integer,Bitmap> monsters=new LruCache<Integer,Bitmap>(8*1024*1024){
        @Override protected int sizeOf(Integer key,Bitmap b){return b.getAllocationByteCount();}
    };
    private final int[] colors={0xff24c7ad,0xff559bff,0xffefac46,0xffbd79eb};
    private final ExecutorService worker=Executors.newSingleThreadExecutor();
    private volatile long handle;
    private volatile boolean destroyed;
    private AndroidCardSource source;
    private File packRoot;
    private int seats=3,activeViewer=-1;
    private int[] pendingState;
    private FfaPrompt prompt;
    private final LinkedHashSet<Integer> picked=new LinkedHashSet<>();
    private LinearLayout root,deckRows; private RadioGroup seatMode;
    private final Spinner[] deckChoices=new Spinner[4];
    private File[] deckFiles;
    private final Handler ui=new Handler(Looper.getMainLooper());
    private FfaAudio audio;
    private boolean suppressHistory;
    private FfaLan.Gate gate;
    private FfaLan.Server server;
    private FfaLan.Client peer;
    private AndroidRoomTls roomTls;
    private int onlineMode=0,networkEpoch=0;
    private boolean netBusy=false;
    private String peerHost,peerInvite;
    private int peerPort;
    private final Runnable pollTask=()->pollNetwork();
    @Override public void onCreate(Bundle state){
        super.onCreate(state);
        getWindow().addFlags(android.view.WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        fullscreen();
        File base=getExternalFilesDir("EDOPro");
        if(base==null)base=new File(getFilesDir(),"EDOPro");
        packRoot=new File(base,"ffa-private");
        audio=new FfaAudio(packRoot);
        showSetup();
    }
    @Override public void onWindowFocusChanged(boolean focused){
        super.onWindowFocusChanged(focused);
        if(focused)fullscreen();
    }
    private void fullscreen(){
        if(android.os.Build.VERSION.SDK_INT>=30){
            android.view.WindowInsetsController c=getWindow().getInsetsController();
            if(c!=null){
                c.hide(android.view.WindowInsets.Type.systemBars());
                c.setSystemBarsBehavior(android.view.WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
            }
        }else getWindow().getDecorView().setSystemUiVisibility(
            View.SYSTEM_UI_FLAG_FULLSCREEN|View.SYSTEM_UI_FLAG_HIDE_NAVIGATION|View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY);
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
        screen("DM + GX DUEL • Free-for-All 2D",true);
        root.addView(text("ดวลเครื่องเดียว หรือ Host/Join ผ่านเครือข่ายโดยตรง • 8,000 LP แยกฝ่าย • MR2020",14,INK));
        root.addView(text("รุ่นทดลอง: เฉพาะการ์ดที่ผ่านการตรวจ ไม่รองรับ AI, Replay, Spectator หรือ NAT relay; เจ้าห้องเลือกเด็คให้ทุกที่นั่ง\nกติกา FFA: เมื่อ Core ขอเลือกคู่ต่อสู้ เอฟเฟ็คจะอยู่ในขอบเขตผู้เล่นที่เลือก; เอฟเฟ็คทุกสนามและต่อเนื่องใช้ขอบเขตที่ผ่านการทดสอบ การ์ดที่ยังไม่รองรับถูกปิด",12,GOLD));
        root.addView(button("เข้าห้องออนไลน์ / LAN",this::showJoin));
        seatMode=new RadioGroup(this);seatMode.setOrientation(RadioGroup.HORIZONTAL);
        for(int n=3;n<=4;n++){RadioButton b=new RadioButton(this);b.setText(n+" คน");b.setTextColor(INK);b.setId(n);seatMode.addView(b);}
        seatMode.check(seats);root.addView(seatMode);
        File directory=new File(packRoot,"deck");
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
        root.addView(button("เริ่มดวลเครื่องเดียว",()->startRoom(false,0)));
        root.addView(button("สร้างห้อง Host / LAN",()->{
            EditText port=new EditText(this);port.setInputType(InputType.TYPE_CLASS_NUMBER);port.setText("7912");
            new AlertDialog.Builder(this).setTitle("พอร์ตของห้องดวล").setView(port)
                .setPositiveButton("สร้าง",(d,w)->{try{int n=Integer.parseInt(port.getText().toString());if(n<1024||n>65535)throw new IllegalArgumentException();startRoom(true,n);}
                    catch(RuntimeException e){Toast.makeText(this,"พอร์ตต้องอยู่ระหว่าง 1024–65535",Toast.LENGTH_SHORT).show();}}).setNegativeButton("ยกเลิก",null).show();
        }));
        root.addView(button("กลับ",this::finish));
    }
    private void startRoom(boolean host,int port){
        final int n=seats;File[] chosen=new File[n];for(int i=0;i<n;i++)chosen[i]=deckFiles[deckChoices[i].getSelectedItemPosition()];
        onlineMode=host?1:0;audio.reset();suppressHistory=false;
        runWork(()->{
            if(handle!=0){NativeFfa.close(handle);handle=0;}
            thumbnails.evictAll();
            source=new AndroidCardSource(packRoot);
            int[][] main=new int[n][],extra=new int[n][];
            for(int i=0;i<n;i++){AndroidCardSource.Deck d=source.deck(chosen[i]);main[i]=d.main;extra[i]=d.extra;}
            long[] seed=new long[4];SecureRandom rng=new SecureRandom();for(int i=0;i<4;i++)seed[i]=rng.nextLong();
            handle=NativeFfa.create(source,n,seed,main,extra);
            if(host){
                gate=new FfaLan.Gate(handle,n,source);roomTls=new AndroidRoomTls();
                server=new FfaLan.Server(roomTls.context,roomTls.certificate,gate,n,new InetSocketAddress(port),source.fingerprint());
                return null;
            }
            return NativeFfa.snapshot(handle,0);
        },v->{if(host)showHostLobby();else pass((int[])v);});
    }
    private static String addresses(){
        List<String> out=new ArrayList<>();
        try{
            Enumeration<NetworkInterface> nets=NetworkInterface.getNetworkInterfaces();
            while(nets!=null&&nets.hasMoreElements()){
                NetworkInterface net=nets.nextElement();if(!net.isUp()||net.isLoopback())continue;
                Enumeration<InetAddress> a=net.getInetAddresses();
                while(a.hasMoreElements()){
                    InetAddress ip=a.nextElement();
                    if(ip.isLoopbackAddress()||ip.isLinkLocalAddress()||ip.isMulticastAddress())continue;
                    out.add(ip.getHostAddress());
                }
            }
        }catch(Exception ignored){}
        return out.isEmpty()?"ไม่พบ IP ของเครือข่าย":String.join("\n",out);
    }
    private void showHostLobby(){
        screen("ห้องดวล Host • "+seats+" คน",true);
        root.addView(text("IP บนเครื่องนี้ (เลือก IP ที่เครื่องอื่นเข้าถึงได้):\n"+addresses()+"\nพอร์ต "+server.port(),15,INK));
        root.addView(text("ส่งรหัสเชิญของแต่ละที่นั่งเป็นการส่วนตัว ห้ามใช้ร่วมกัน • ไม่เปิดพอร์ตเราเตอร์อัตโนมัติ",12,GOLD));
        for(int i=1;i<seats;i++){
            final String invite=server.invite(i);
            root.addView(button("คัดลอกรหัสผู้เล่น "+(i+1)+(server.connected(i)?" • เชื่อมต่อแล้ว":""),()->{
                ClipboardManager clipboard=(ClipboardManager)getSystemService(CLIPBOARD_SERVICE);
                clipboard.setPrimaryClip(ClipData.newPlainText("DMGX Invite",invite));
                Toast.makeText(this,"คัดลอกแล้ว",Toast.LENGTH_SHORT).show();
            }));
        }
        root.addView(button("ตรวจผู้เล่น",this::showHostLobby));
        root.addView(button("เข้าสนามของเจ้าห้อง (ผู้เล่น 1)",()->runWork(()->gate.poll(0),v->showNetworkView((FfaLan.View)v))));
        root.addView(button("ปิดห้อง",()->{closeRoom();showSetup();}));
    }
    private EditText field(String hint,int type){
        EditText e=new EditText(this);e.setSingleLine(true);e.setHint(hint);e.setHintTextColor(0xffaabdd0);e.setTextColor(INK);
        e.setInputType(type);root.addView(e);return e;
    }
    private void showJoin(){
        screen("เข้าห้องดวล • 2D",true);
        root.addView(text("ใช้ IP และพอร์ตของเจ้าห้อง (LAN/Hotspot หรือ IP ที่เข้าถึงได้จริง) และรหัสที่นั่งส่วนตัว",14,INK));
        EditText host=field("IP / ชื่อโฮสต์",InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_URI);
        EditText port=field("พอร์ต",InputType.TYPE_CLASS_NUMBER);port.setText("7912");
        EditText token=field("รหัสที่นั่ง",InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD);
        root.addView(button("เชื่อมต่อ",()->{
            try{
                peerHost=host.getText().toString().trim();peerPort=Integer.parseInt(port.getText().toString());peerInvite=token.getText().toString().trim();
                if(peerHost.isEmpty()||peerPort<1||peerPort>65535)throw new IllegalArgumentException("IP/พอร์ตไม่ถูกต้อง");
                FfaLan.Invite.parse(peerInvite);onlineMode=2;connectPeer();
            }catch(Exception e){Toast.makeText(this,"ตรวจ IP พอร์ต และรหัสเชิญ",Toast.LENGTH_LONG).show();}
        }));
        root.addView(button("กลับ",this::showSetup));
    }
    private void connectPeer(){
        audio.reset();suppressHistory=true;
        runWork(()->{
            if(peer!=null)peer.close();
            if(source==null)source=new AndroidCardSource(packRoot);
            peer=new FfaLan.Client(peerHost,peerPort,FfaLan.Invite.parse(peerInvite),source.fingerprint());
            return peer.poll();
        },v->showNetworkView((FfaLan.View)v));
    }
    private FfaLan.View networkPoll()throws Exception{return onlineMode==1?gate.poll(0):peer.poll();}
    private void showNetworkView(FfaLan.View v){
        if(onlineMode==0||destroyed)return;
        pendingState=v.state;activeViewer=v.seat;picked.clear();
        audio.consume(v.cues,v.seat,suppressHistory);suppressHistory=false;
        if(v.state[9]!=0){failure(new IllegalStateException("Core หยุดทำงาน"));return;}
        if(v.state[3]>=-1&&v.state[7]<0){
            screen("จบการดวล");root.addView(text(v.state[3]==-1?"ผลเสมอ":"ผู้เล่น "+(v.state[3]+1)+" ชนะ!",24,GOLD));
            root.addView(button("กลับ",()->{closeRoom();showSetup();}));return;
        }
        try{prompt=v.prompt.length==0?null:FfaPrompt.parse(v.prompt,v.state[10]);}
        catch(RuntimeException e){failure(e);return;}
        renderBoard();
        schedulePoll();
    }
    private void schedulePoll(){ui.removeCallbacks(pollTask);if(onlineMode!=0&&!destroyed)ui.postDelayed(pollTask,1600);}
    private void pollNetwork(){
        if(onlineMode==0||destroyed||netBusy)return;
        final int epoch=networkEpoch;netBusy=true;
        worker.submit(()->{
            try{
                FfaLan.View v=networkPoll();
                runOnUiThread(()->{
                    if(destroyed||epoch!=networkEpoch)return;
                    netBusy=false;
                    if(!Arrays.equals(pendingState,v.state))showNetworkView(v);
                    else{audio.consume(v.cues,v.seat,false);schedulePoll();}
                });
            }catch(Exception e){runOnUiThread(()->{
                if(destroyed||epoch!=networkEpoch)return;netBusy=false;networkDisconnected(e);
            });}
        });
    }
    private void networkDisconnected(Throwable e){
        ui.removeCallbacks(pollTask);screen("การเชื่อมต่อขัดข้อง");
        root.addView(text("ตรวจเครือข่ายและเจ้าห้อง • การดวลไม่ได้เลือกคำสั่งแทนผู้เล่น",14,INK));
        root.addView(text(e.getMessage()==null?"ขาดการเชื่อมต่อ":e.getMessage(),12,GOLD));
        if(onlineMode==2)root.addView(button("เชื่อมต่อที่นั่งเดิมอีกครั้ง",this::connectPeer));
        else if(onlineMode==1)root.addView(button("ลองรีเฟรช",()->runWork(()->gate.poll(0),v->showNetworkView((FfaLan.View)v))));
        root.addView(button("ออก",()->{closeRoom();showSetup();}));
    }
    private void pass(int[] s){
        pendingState=s;prompt=null;picked.clear();activeViewer=-1;
        if(handle!=0)try{audio.consume(NativeFfa.cues(handle),Math.max(0,s[7]),false);}catch(RuntimeException ignored){}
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
    private Bitmap monsterImage(int id,Bitmap card){
        Bitmap cached=monsters.get(id);if(cached!=null)return cached;
        File f=source.monsterSprite(id);
        Bitmap out=null;
        if(f!=null){
            BitmapFactory.Options o=new BitmapFactory.Options();o.inJustDecodeBounds=true;
            BitmapFactory.decodeFile(f.getPath(),o);
            if(o.outWidth>0&&o.outHeight>0&&o.outWidth<=2048&&o.outHeight<=2048){
                o.inSampleSize=1;
                while(Math.max(o.outWidth,o.outHeight)/o.inSampleSize>320)o.inSampleSize*=2;
                o.inJustDecodeBounds=false;o.inPreferredConfig=Bitmap.Config.ARGB_8888;
                out=BitmapFactory.decodeFile(f.getPath(),o);
            }
        }
        if(out==null&&card!=null){
            int w=card.getWidth(),h=card.getHeight();
            int x=w*9/100,y=h*18/100,r=w*91/100,b=h*(source.isPendulum(id)?49:67)/100;
            if(r>x&&b>y)out=Bitmap.createBitmap(card,x,y,r-x,b-y);
        }
        if(out!=null)monsters.put(id,out);
        return out;
    }
    private View monsterBillboard(Bitmap card,Bitmap monster){
        return new View(this){
            private final android.graphics.Paint paint=new android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG|android.graphics.Paint.FILTER_BITMAP_FLAG);
            private void drawFit(android.graphics.Canvas canvas,Bitmap b,float l,float t,float r,float bottom){
                if(b==null||r<=l||bottom<=t)return;
                float scale=Math.min((r-l)/b.getWidth(),(bottom-t)/b.getHeight());
                float w=b.getWidth()*scale,h=b.getHeight()*scale;
                float x=(l+r-w)/2f,y=bottom-h;
                canvas.drawBitmap(b,null,new android.graphics.RectF(x,y,x+w,y+h),paint);
            }
            @Override protected void onDraw(android.graphics.Canvas canvas){
                super.onDraw(canvas);
                float w=getWidth(),h=getHeight();
                // Original card stays visible below a separate 2D image.
                drawFit(canvas,card,w*.18f,h*.49f,w*.82f,h*.99f);
                paint.setColor(0x66000000);
                canvas.drawOval(new android.graphics.RectF(w*.2f,h*.61f,w*.8f,h*.73f),paint);
                paint.setColor(Color.WHITE);
                drawFit(canvas,monster,w*.03f,0,w*.97f,h*.68f);
            }
        };
    }
    private View cardTile(String label,int id,int color,boolean occupied){return cardTile(label,id,color,occupied,false);}
    private View cardTile(String label,int id,int color,boolean occupied,boolean faceUpMonster){
        LinearLayout tile=linear(LinearLayout.VERTICAL);tile.setGravity(Gravity.CENTER);
        tile.setBackground(bg(occupied?0xff2b4354:DARK,color));
        Bitmap img=thumbnail(id,128);
        Bitmap sprite=faceUpMonster&&source.showMonsterSprites()&&source.isMonster(id)?monsterImage(id,img):null;
        if(sprite!=null){
            tile.addView(monsterBillboard(img,sprite),new LinearLayout.LayoutParams(-1,0,1));
        }else if(img!=null){
            ImageView picture=new ImageView(this);picture.setScaleType(ImageView.ScaleType.FIT_CENTER);
            picture.setImageBitmap(img);tile.addView(picture,new LinearLayout.LayoutParams(-1,0,1));
        }
        TextView info=text(label,10,INK);info.setGravity(Gravity.CENTER);info.setMaxLines(img==null&&sprite==null?3:faceUpMonster?2:1);
        tile.addView(info,new LinearLayout.LayoutParams(-1,img==null&&sprite==null?-1:-2));
        if(id>0){tile.setContentDescription(source.name(id));tile.setOnClickListener(v->inspectCard(id));}
        return tile;
    }
    private void inspectPile(int[] s,int who,int loc){
        LinearLayout list=linear(LinearLayout.VERTICAL);int off=11+6*s[0],n=s[off],total=0;
        for(int k=0;k<n;k++){int o=off+1+8*k;if(s[o]!=who||s[o+1]!=loc||s[o+3]==0)continue;
            int id=s[o+4];total++;Button b=button(source.name(id),()->inspectCard(id));b.setEnabled(id>0);list.addView(b);
        }
        if(total==0)list.addView(text("ไม่มีการ์ด",15,INK));
        list.setBackgroundColor(DARK);ScrollView sc=new ScrollView(this);sc.addView(list);
        new AlertDialog.Builder(this).setTitle((loc==16?"สุสาน":"เนรเทศ")+" ผู้เล่น "+(who+1)).setView(sc).setPositiveButton("ปิด",null).show();
    }
    private void declarationPanel(LinearLayout commands,FfaPrompt p){
        EditText search=new EditText(this);search.setSingleLine(true);search.setTextColor(INK);search.setHintTextColor(0xff9bacbb);
        search.setHint("ค้นชื่อการ์ดหรือรหัส");commands.addView(search);
        LinearLayout results=linear(LinearLayout.VERTICAL);commands.addView(button("ค้นหา",()->{
            results.removeAllViews();
            List<Integer> cards=source.searchDeclarations(p,search.getText().toString(),50);
            if(cards.isEmpty())results.addView(text("ไม่พบการ์ดที่ตรงเงื่อนไข",14,GOLD));
            for(int id:cards){Button b=button(source.name(id)+" (#"+id+")",()->respond(Collections.singletonList(id)));b.setOnLongClickListener(v->{inspectCard(id);return true;});results.addView(b);}
            if(cards.size()==50)results.addView(text("แสดงสูงสุด 50 รายการ — ระบุชื่อให้ละเอียดขึ้น",12,INK));
        }));commands.addView(results);
    }
    private void counterPanel(LinearLayout commands,FfaPrompt p){
        commands.addView(text("ต้องนำเคาน์เตอร์ออก "+p.target+" ตัว",15,INK));
        List<EditText> inputs=new ArrayList<>();
        for(FfaPrompt.Choice c:p.choices){
            commands.addView(text(source.name(c.code)+" • ผู้เล่น "+(c.seat+1)+" • มี "+c.value,13,INK));
            EditText q=new EditText(this);q.setTextColor(INK);q.setInputType(InputType.TYPE_CLASS_NUMBER);q.setSingleLine(true);q.setText("0");inputs.add(q);commands.addView(q);
        }
        commands.addView(button("ยืนยัน",()->{List<Integer> values=new ArrayList<>();try{for(EditText e:inputs)values.add(Integer.parseInt(e.getText().toString()));}catch(NumberFormatException e){Toast.makeText(this,"ระบุจำนวนเคาน์เตอร์",Toast.LENGTH_SHORT).show();return;}respond(values);}));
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
        // Each opponent has a separate field. Pair them in landscape and
        // put the local player's field last, without changing game state.
        LinearLayout pair=null;
        for(int o=1;o<=s[0];o++){
            int seat=(viewer+o)%s[0];
            if((o-1)%2==0){pair=linear(LinearLayout.HORIZONTAL);board.addView(pair,new LinearLayout.LayoutParams(-1,-2));}
            LinearLayout area=linear(LinearLayout.VERTICAL);area.setBackground(bg(0xff102233,colors[seat]));
            TextView label=text("สนามผู้เล่น "+(seat+1)+(seat==viewer?" (คุณ)":""),12,colors[seat]);area.addView(label);
            for(int zone:new int[]{4,8}){
                LinearLayout row=linear(LinearLayout.HORIZONTAL);
                for(int k=0;k<(zone==4?7:8);k++){
                    int[] c=slots.get((seat<<16)|(zone<<8)|k);String name=c==null||c[3]==0?(zone==4?(k<5?"M"+(k+1):"EX"+(k-4)):(k<5?"S"+(k+1):"F/P")):source.name(c[4]);
                    if(c!=null&&c[3]!=0&&zone==4&&c[4]!=0)name+="\n"+c[6]+"/"+c[7];
                    int visibleId=c!=null&&c[3]!=0?c[4]:0;
                    boolean upright=c!=null&&visibleId>0&&zone==4&&(c[5]&5)!=0;
                    View card=cardTile(name,visibleId,colors[seat],c!=null&&c[3]!=0,upright);
                    LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(0,dp(zone==4?76:48),1);lp.setMargins(dp(1),dp(1),dp(1),dp(1));row.addView(card,lp);
                }area.addView(row);
            }
            LinearLayout piles=linear(LinearLayout.HORIZONTAL);
            final int who=seat;
            for(int loc:new int[]{16,32}){
                final int zone=loc;int qty=s[11+6*who+(zone==16?3:4)];
                Button b=button((zone==16?"สุสาน ":"เนรเทศ ")+qty,()->inspectPile(s,who,zone));
                b.setTextSize(11);piles.addView(b,new LinearLayout.LayoutParams(0,dp(44),1));
            }
            area.addView(piles);
            LinearLayout.LayoutParams field=new LinearLayout.LayoutParams(0,-2,1);field.setMargins(dp(2),dp(2),dp(2),dp(2));pair.addView(area,field);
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
        if(p==null){
            commands.addView(text("รอคำสั่งผู้เล่น "+(s[7]+1),16,GOLD));
            commands.addView(text("อัปเดตอัตโนมัติจากเจ้าห้อง",12,INK));
        }else{
        commands.addView(text(p.title,17,GOLD));
        if(p.mode==7)declarationPanel(commands,p);
        else if(p.mode==5)counterPanel(commands,p);
        else {
        for(FfaPrompt.Choice c:p.mandatory){Button b=button(c.label+" • "+source.name(c.code),()->inspectCard(c.code));commands.addView(b);}
        for(int i=0;i<p.choices.size();i++){
            final int idx=i;FfaPrompt.Choice c=p.choices.get(i);
            String label=c.label+(c.code>0?" • "+source.name(c.code):"")+(c.seat>=0?" • P"+(c.seat+1):"");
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
            commands.addView(text(p.mode==6&&p.atLeast?"เลือกผลรวมอย่างน้อย "+p.target:p.mode==4?"เลือกตามลำดับที่ต้องการ":"เลือก "+p.min+"–"+p.max+" รายการ",12,INK));
            commands.addView(button("ยืนยัน",()->respond(new ArrayList<>(picked))));
            if(p.cancel)commands.addView(button("ยกเลิก",()->respond(Collections.emptyList())));
        }
        }
        }
        commands.addView(button("ออกจากการดวลทดลอง",()->new AlertDialog.Builder(this).setMessage("ยืนยันออกจากการดวลนี้?")
            .setPositiveButton("ออก",(d,w)->{closeRoom();showSetup();}).setNegativeButton("เล่นต่อ",null).show()));
    }
    private void respond(List<Integer> list){
        final byte[] response;
        try{if(prompt.mode==7&&(list.size()!=1||!prompt.isDeclarable(list.get(0),source.readCard(list.get(0)))))throw new IllegalArgumentException("การ์ดไม่ตรงเงื่อนไข");response=prompt.response(list);}catch(RuntimeException e){Toast.makeText(this,e.getMessage(),Toast.LENGTH_SHORT).show();return;}
        final int seq=pendingState[6],seat=activeViewer;
        if(onlineMode!=0){
            ui.removeCallbacks(pollTask);
            // Reject stale polling callbacks and avoid replacing a newly submitted selection.
            networkEpoch++;netBusy=false;
            final List<Integer> selected=new ArrayList<>(list);
            final int epoch=networkEpoch;
            screen("กำลังส่งคำสั่งไปยังเจ้าห้อง…");
            worker.submit(()->{
                try{
                    FfaLan.View v=onlineMode==1?gate.submit(0,seq,selected):peer.submit(seq,selected);
                    runOnUiThread(()->{if(!destroyed&&epoch==networkEpoch)showNetworkView(v);});
                }catch(Exception e){runOnUiThread(()->{if(!destroyed&&epoch==networkEpoch)networkDisconnected(e);});}
            });
        }else runWork(()->{NativeFfa.respond(handle,seat,seq,response);return NativeFfa.snapshot(handle,0);},v->pass((int[])v));
    }
    private void closeRoom(){
        ui.removeCallbacks(pollTask);networkEpoch++;onlineMode=0;netBusy=false;audio.reset();
        worker.submit(()->{
            if(peer!=null){peer.close();peer=null;}
            if(server!=null){server.close();server=null;}
            if(roomTls!=null){roomTls.close();roomTls=null;}
            gate=null;long h=handle;handle=0;if(h!=0)NativeFfa.close(h);
        });
    }
    @Override protected void onDestroy(){destroyed=true;try{closeRoom();}finally{worker.shutdown();}super.onDestroy();}
}

