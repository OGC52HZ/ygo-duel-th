package io.github.ogc52hz.fteventqa;
import android.app.Activity;
import android.os.Bundle;
import android.util.Log;
import android.widget.TextView;
import java.io.InputStream;
import java.io.FileOutputStream;
import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
public final class MainActivity extends Activity {
    private static final String TAG="DMGX_FTEVENT_QA";
    private static native int nativeRun(byte[] latin,byte[] thai);
    private void stage(String s){
        Log.i(TAG,s);try(FileOutputStream out=openFileOutput("qa-status.txt",MODE_APPEND)){
            out.write((s+"\n").getBytes(StandardCharsets.UTF_8));
        }catch(Exception e){Log.e(TAG,"status",e);}
    }
    private byte[] load(String name)throws Exception{
        try(InputStream in=getAssets().open(name);ByteArrayOutputStream out=new ByteArrayOutputStream()){
            byte[] b=new byte[8192];for(int n;(n=in.read(b))!=-1;)out.write(b,0,n);return out.toByteArray();
        }
    }
    @Override public void onCreate(Bundle state){
        super.onCreate(state);stage("STAGE onCreate");TextView t=new TextView(this);
        t.setText("DMGX source-built font and local event QA");setContentView(t);
        new Thread(new Runnable(){@Override public void run(){
            try{byte[] l=load("latin.ttf"), th=load("thai.ttf");stage("STAGE loading JNI");
                System.loadLibrary("dmgx_ftevent_qa");stage("STAGE native library loaded");
                if(nativeRun(l,th)==0)stage("PASS FreeType and libevent Android");else stage("FAIL native");
            }catch(Throwable e){stage("FAIL exception="+e.getClass().getName());Log.e(TAG,"failure",e);}
        }},"ftevent-native-qa").start();
    }
}
