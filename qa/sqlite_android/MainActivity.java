package io.github.ogc52hz.sqliteqa;
import android.app.Activity;
import android.os.Bundle;
import android.util.Log;
import android.widget.TextView;
import java.io.File;
import java.io.FileOutputStream;
import java.nio.charset.StandardCharsets;
public final class MainActivity extends Activity {
    private static final String TAG="DMGX_SQLITE_QA";
    private static native int nativeRun(String path);
    private void stage(String s){
        Log.i(TAG,s);
        try(FileOutputStream out=openFileOutput("qa-status.txt",MODE_APPEND)){
            out.write((s+"\n").getBytes(StandardCharsets.UTF_8));
        }catch(Exception e){Log.e(TAG,"status write",e);}
    }
    @Override public void onCreate(Bundle state){
        super.onCreate(state);stage("STAGE onCreate");
        TextView label=new TextView(this);label.setText("DMGX SQLite source-build synthetic 25,217 rows");setContentView(label);
        new Thread(new Runnable(){
            @Override public void run(){
                try{
                    File fixture=new File(getFilesDir(),"synthetic.cdb");
                    if(fixture.exists())throw new IllegalStateException("Fixture must be absent");
                    stage("STAGE loading JNI");System.loadLibrary("dmgx_sqlite_qa");
                    stage("STAGE native library loaded");
                    if(nativeRun(fixture.getAbsolutePath())==0)stage("PASS SQLite Android 25217 synthetic rows");
                    else stage("FAIL SQLite native");
                }catch(Throwable e){stage("FAIL SQLite exception="+e.getClass().getName());Log.e(TAG,"failure",e);}
            }
        },"sqlite-synthetic-qa").start();
    }
}
