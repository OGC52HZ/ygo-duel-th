package io.github.edo9300.edopro;

import android.app.Activity;
import android.app.AlertDialog;
import android.app.ProgressDialog;
import android.content.Intent;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import java.io.*;
import java.util.concurrent.atomic.AtomicBoolean;

/** Explicit launcher shortcut only; never alters original NativeActivity or silently imports. */
public final class PictureImportActivity extends Activity {
    private static final int PICK_ZIP=27127;
    private static final String ACTION="io.github.edo9300.edopro.intent.action.IMPORT_PICTURES";
    private static final AtomicBoolean BUSY=new AtomicBoolean();
    private final AtomicBoolean cancelled=new AtomicBoolean();
    private File game;
    private ProgressDialog progress;
    private boolean pickerStarted;

    @Override public void onCreate(Bundle state){
        super.onCreate(state);
        if(Build.VERSION.SDK_INT<28 || getIntent()==null || !ACTION.equals(getIntent().getAction())){finish();return;}
        game=getExternalFilesDir("EDOPro");
        if(game==null)game=new File(getFilesDir(),"EDOPro");
        if(!new File(getFilesDir(),"assets_copied").isFile() ||
           !new File(game,"config").isDirectory() || !new File(game,"script").isDirectory()){
            message("เปิดเกมครั้งแรกให้เตรียมข้อมูลเสร็จก่อน แล้วจึงใช้ทางลัดนำเข้ารูปการ์ด");return;
        }
        if(state!=null && state.getBoolean("pickerStarted",false)){pickerStarted=true;return;}
        new AlertDialog.Builder(this)
            .setTitle("นำเข้ารูปการ์ดจาก ZIP")
            .setMessage("เลือก ZIP รูปการ์ด EDOPro ที่อยู่ในเครื่องและคุณมีสิทธิ์ใช้ รูป JPEG/PNG ต้องมีชื่อเป็นรหัสการ์ด ไม่เกิน 2 GB ต่อชุด ระบบไม่ดาวน์โหลด ไม่ทับรูปเดิม และไม่ลบไฟล์เดิม ควรปิดการดวลก่อน และเปิดเกมใหม่หลังนำเข้า")
            .setPositiveButton("เลือกไฟล์ ZIP",(d,w)->pick())
            .setNegativeButton("ยกเลิก",(d,w)->finish())
            .setOnCancelListener(d->finish()).show();
    }
    @Override protected void onSaveInstanceState(Bundle out){super.onSaveInstanceState(out);out.putBoolean("pickerStarted",pickerStarted);}
    private void pick(){
        Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT);
        i.addCategory(Intent.CATEGORY_OPENABLE);
        i.setType("application/zip");
        i.putExtra(Intent.EXTRA_MIME_TYPES,new String[]{"application/zip","application/x-zip-compressed","application/octet-stream"});
        i.putExtra(Intent.EXTRA_LOCAL_ONLY,true);
        i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        try{pickerStarted=true;startActivityForResult(i,PICK_ZIP);}
        catch(RuntimeException e){message("ไม่พบตัวเลือกไฟล์ในเครื่อง");}
    }
    @Override protected void onActivityResult(int request,int result,Intent data){
        super.onActivityResult(request,result,data);
        if(request!=PICK_ZIP)return;
        pickerStarted=false;
        if(result!=RESULT_OK || data==null || data.getData()==null){finish();return;}
        Uri uri=data.getData();
        // Only Android's local document providers; no network/cloud URI or arbitrary input.
        String authority=uri.getAuthority();
        if(!"content".equals(uri.getScheme()) ||
           !("com.android.externalstorage.documents".equals(authority) ||
             "com.android.providers.downloads.documents".equals(authority) ||
             "com.android.providers.media.documents".equals(authority))){
            message("กรุณาเลือกไฟล์ ZIP จากหน่วยความจำเครื่องหรือโฟลเดอร์ดาวน์โหลดในเครื่อง");return;
        }
        if(!BUSY.compareAndSet(false,true)){message("กำลังนำเข้ารูปชุดอื่นอยู่ กรุณารอให้เสร็จ");return;}
        progress=new ProgressDialog(this);
        progress.setTitle("ตรวจและนำเข้ารูปการ์ด");
        progress.setMessage("กำลังอ่าน ZIP จากเครื่อง...");
        progress.setIndeterminate(true);progress.setCancelable(true);
        progress.setCanceledOnTouchOutside(false);progress.setOnCancelListener(d->cancelled.set(true));
        progress.show();
        new Thread(()->{
            String text;
            try(InputStream in=getContentResolver().openInputStream(uri)){
                if(in==null)throw new IOException("unreadable local document");
                PictureZipImport.Result r=PictureZipImport.run(game,in,
                    PictureImportActivity::validImage,cancelled::get,
                    (images,entries)->runOnUiThread(()->{
                        if(!isFinishing() && !isDestroyed() && progress!=null && progress.isShowing())
                            progress.setMessage("ตรวจแล้ว "+entries+" รายการ / รูปใหม่ "+images+" รูป");
                    }),PictureZipImport.PRODUCTION);
                text=(r.committed?"นำเข้าแล้ว "+r.imported+" รูป":"ไม่มีรูปใหม่ที่นำเข้า")+
                    "\nรูปเดิมที่ข้าม "+r.existing+"\nรหัสซ้ำใน ZIP "+r.duplicate+
                    "\nรูปไม่ถูกต้อง "+r.invalid+"\nไฟล์อื่นที่ข้าม "+r.ignored+
                    "\nระบบไม่ทับรูปเดิม ปิดแล้วเปิดเกมใหม่เพื่อโหลดรูป";
            }catch(PictureZipImport.ImportCancelled e){
                text="ยกเลิกการนำเข้าแล้ว ระบบไม่เปลี่ยนรูปเดิม";
            }catch(IOException|RuntimeException e){
                text="นำเข้าไม่สำเร็จ: ZIP ไม่ถูกต้อง เกินขนาด/จำนวน หรือพื้นที่ไม่พอ ระบบไม่เปลี่ยนรูปเดิม";
            }finally{BUSY.set(false);}
            final String done=text;
            runOnUiThread(()->{
                if(isFinishing() || isDestroyed())return;
                if(progress!=null && progress.isShowing())progress.dismiss();
                message(done);
            });
        },"DMGX-local-pics").start();
    }
    private static boolean validImage(File file,String ext){
        BitmapFactory.Options o=new BitmapFactory.Options();
        o.inJustDecodeBounds=true;BitmapFactory.decodeFile(file.getAbsolutePath(),o);
        String mime=ext.equals("png")?"image/png":"image/jpeg";
        if(!mime.equals(o.outMimeType)||o.outWidth<=0||o.outHeight<=0||
                o.outWidth>4096||o.outHeight>4096||((long)o.outWidth*o.outHeight)>16777216L)return false;
        int sample=1;
        while(((long)o.outWidth*o.outHeight)/(sample*sample)>1048576L)sample*=2;
        BitmapFactory.Options dec=new BitmapFactory.Options();
        dec.inSampleSize=sample;dec.inPreferredConfig=Bitmap.Config.ARGB_8888;
        Bitmap b=null;
        try{b=BitmapFactory.decodeFile(file.getAbsolutePath(),dec);return b!=null && b.getWidth()>0 && b.getHeight()>0;}
        catch(OutOfMemoryError|RuntimeException e){return false;}
        finally{if(b!=null)b.recycle();}
    }
    private void message(String text){
        if(isFinishing()||isDestroyed())return;
        new AlertDialog.Builder(this).setTitle("นำเข้ารูปการ์ด").setMessage(text)
            .setPositiveButton("ปิด",(d,w)->finish()).setOnCancelListener(d->finish()).show();
    }
    @Override protected void onDestroy(){
        cancelled.set(true);
        if(progress!=null && progress.isShowing())progress.dismiss();
        super.onDestroy();
    }
}
