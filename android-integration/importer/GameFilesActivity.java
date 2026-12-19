// SPDX-License-Identifier: AGPL-3.0-or-later
package io.github.edo9300.edopro;

import android.app.*;
import android.content.*;
import android.database.Cursor;
import android.net.Uri;
import android.os.Bundle;
import android.provider.OpenableColumns;
import android.widget.*;
import java.io.*;

/** Android SAF file chooser for user decks/replays. No access to the original installation. */
public final class GameFilesActivity extends Activity {
    private static final int IMPORT=501,EXPORT=502,SKIN=503;
    private File root,pending;
    private boolean busy;
    @Override public void onCreate(Bundle state){
        super.onCreate(state);root=new File(getFilesDir(),"multiplayer_lab");
        if(state!=null){String name=state.getString("pending");if(name!=null)for(File f:GameFileTransfer.files(root))if(f.getPath().equals(name))pending=f;}
        show();
    }
    @Override public void onSaveInstanceState(Bundle state){if(pending!=null)state.putString("pending",pending.getPath());super.onSaveInstanceState(state);}
    private Button button(String s,Runnable r){Button b=new Button(this);b.setText(s);b.setAllCaps(false);b.setOnClickListener(v->{if(!busy)r.run();});return b;}
    private void show(){
        ScrollView scroll=new ScrollView(this);LinearLayout body=new LinearLayout(this);body.setOrientation(LinearLayout.VERTICAL);scroll.addView(body);setContentView(scroll);
        TextView t=new TextView(this);t.setText("เด็คและรีเพลย์ใน DM + GX DUEL • ข้อมูลแยกจากเกมเดิม");t.setTextSize(18);body.addView(t);
        body.addView(button("นำเข้า .ydk / .yrp / .yrpX",()->{
            Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT);i.addCategory(Intent.CATEGORY_OPENABLE);i.setType("*/*");i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            startActivityForResult(i,IMPORT);
        }));
        body.addView(button("นำเข้าสกิน 2D ZIP",()->{
            Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT);i.addCategory(Intent.CATEGORY_OPENABLE);i.setType("*/*");i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            startActivityForResult(i,SKIN);
        }));
        File[] files=GameFileTransfer.files(root);
        for(File f:files)body.addView(button("ส่งออก • "+f.getName(),()->{
            pending=f;
            Intent i=new Intent(Intent.ACTION_CREATE_DOCUMENT);i.addCategory(Intent.CATEGORY_OPENABLE);i.setType("application/octet-stream");i.putExtra(Intent.EXTRA_TITLE,f.getName());i.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION);
            startActivityForResult(i,EXPORT);
        }));
        body.addView(button("กลับ",this::finish));
    }
    private String title(Uri u)throws IOException{
        try(Cursor c=getContentResolver().query(u,new String[]{OpenableColumns.DISPLAY_NAME},null,null,null)){
            if(c!=null&&c.moveToFirst()&&!c.isNull(0))return c.getString(0);
        }
        throw new IOException("ไม่พบชื่อไฟล์");
    }
    private String importSkin(Uri uri)throws Exception{
        File stage=new File(getFilesDir(),"skin-stage-"+java.util.UUID.randomUUID());
        File dest=new File(root,"skin"), backup=new File(getFilesDir(),"skin-backup-"+java.util.UUID.randomUUID());
        if(!stage.mkdir())throw new IOException("Cannot stage skin");
        try{
            ZipGameImport.Result result;
            try(InputStream in=getContentResolver().openInputStream(uri)){result=ZipGameImport.extractSkin(in,stage);}
            if(dest.isDirectory())ZipGameImport.mergeMissing(dest,stage);
            boolean had=dest.exists();
            if(had&&!dest.renameTo(backup))throw new IOException("Cannot back up skins");
            if(!stage.renameTo(dest)){
                if(had&&!backup.renameTo(dest))throw new IOException("Previous skin preserved but restore failed");
                throw new IOException("Cannot install skin");
            }
            return "เพิ่มสกิน "+result.accepted+" ไฟล์ • เลือกสกินใน Settings ของเกม";
        }finally{if(stage.exists())ZipGameImport.deleteStage(stage);}
    }
    @Override protected void onActivityResult(int req,int code,Intent data){
        super.onActivityResult(req,code,data);if(code!=RESULT_OK||data==null||data.getData()==null||(req!=IMPORT&&req!=EXPORT&&req!=SKIN)||busy)return;
        Uri uri=data.getData();File target=pending;pending=null;busy=true;
        new Thread(()->{
            String status;
            try{
                if(req==SKIN){status=importSkin(uri);}
                else if(req==IMPORT){String name=title(uri);try(InputStream in=getContentResolver().openInputStream(uri)){
                    File f=GameFileTransfer.importFile(root,name,in);status="นำเข้าสำเร็จ: "+f.getName();
                }}else{
                    if(target==null||!target.isFile()||!target.getCanonicalPath().startsWith(root.getCanonicalPath()+File.separator))throw new IOException("ไม่พบไฟล์");
                    String dir=GameFileTransfer.directory(target.getName());
                    try(InputStream in=new FileInputStream(target);OutputStream out=getContentResolver().openOutputStream(uri,"w")){
                        GameFileTransfer.bounded(in,out,GameFileTransfer.limit(dir));status="ส่งออกสำเร็จ";
                    }
                }
            }catch(Exception e){status="ไม่สำเร็จ: "+e.getMessage();}
            final String message=status;
            runOnUiThread(()->{if(isFinishing()||isDestroyed())return;busy=false;Toast.makeText(this,message,Toast.LENGTH_LONG).show();show();});
        },"DMGX-file-transfer").start();
    }
}
