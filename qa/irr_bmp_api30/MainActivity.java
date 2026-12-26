package io.github.ogc52hz.irrqa;

import android.app.Activity;
import android.os.Bundle;
import android.util.Log;
import android.widget.TextView;
import java.io.InputStream;
import java.io.FileOutputStream;
import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;

public final class MainActivity extends Activity {
    private static final String TAG="DMGX_IRR_QA";
    private static native int nativeRun(byte[] png, byte[] jpeg, byte[] bmp);
    private void stage(String s) {
        Log.i(TAG,s);
        try(FileOutputStream out=openFileOutput("qa-status.txt",MODE_APPEND)) {
            out.write((s+"\n").getBytes(StandardCharsets.UTF_8));
        } catch(Exception e) { Log.e(TAG,"status write",e); }
    }
    private byte[] load(String name) throws Exception {
        try(InputStream in=getAssets().open(name);ByteArrayOutputStream out=new ByteArrayOutputStream()) {
            byte[] buf=new byte[8192];
            for(int n;(n=in.read(buf))!=-1;)out.write(buf,0,n);
            return out.toByteArray();
        }
    }
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        stage("STAGE onCreate");
        TextView label=new TextView(this);
        label.setText("DMGX source-built Irrlicht synthetic image QA");
        setContentView(label);
        new Thread(new Runnable() {
            @Override public void run() {
                try {
                    byte[] png=load("fixture.png"), jpeg=load("fixture.jpg"), bmp=load("fixture.bmp");
                    stage("STAGE loading JNI");
                    System.loadLibrary("dmgx_irr_qa");
                    stage("STAGE native library loaded");
                    int result=nativeRun(png,jpeg,bmp);
                    if(result==0)stage("PASS original Irrlicht PNG JPEG and BMP");
                    else stage("FAIL Irrlicht result="+result);
                } catch(Throwable e) {
                    stage("FAIL Irrlicht exception="+e.getClass().getName());Log.e(TAG,"failure detail",e);
                }
            }
        },"irr-synthetic-image-decoder").start();
    }
}
