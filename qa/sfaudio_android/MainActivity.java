package io.github.ogc52hz.sfaudioqa;

import android.app.Activity;
import android.os.Bundle;
import android.util.Log;
import android.widget.TextView;
import java.io.InputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.nio.charset.StandardCharsets;

public final class MainActivity extends Activity {
    private static final String TAG = "DMGX_SFAUDIO_QA";
    private static native int nativeRun(String backend, String path);
    private void stage(String line) {
        Log.i(TAG, line);
        try (FileOutputStream out = openFileOutput("qa-status.txt", MODE_APPEND)) {
            out.write((line + "\n").getBytes(StandardCharsets.UTF_8));
        } catch (Exception e) { Log.e(TAG, "status file write failed", e); }
    }
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        stage("STAGE onCreate");
        TextView label = new TextView(this);
        label.setText("DMGX synthetic source-built audio tests");
        setContentView(label);
        final String backend = getIntent().getStringExtra("backend");
        if (!"null".equals(backend) && !"opensl".equals(backend)) {
            stage("FAIL invalid backend");
            return;
        }
        new Thread(new Runnable() {
            @Override public void run() {
                try {
                    stage("STAGE fixture copy="+backend);
                    for (String ext : new String[]{"wav","flac","ogg","mp3"}) {
                        String name = "pulse." + ext;
                        try (InputStream in = getAssets().open(name);
                             FileOutputStream out = new FileOutputStream(new File(getFilesDir(),name))) {
                            byte[] b = new byte[8192];
                            for (int n; (n=in.read(b))!=-1;) out.write(b,0,n);
                        }
                    }
                    stage("STAGE before_load="+backend);
                    System.loadLibrary("dmgx_sfaudio_qa");
                    stage("STAGE after_load="+backend);
                    int r=nativeRun(backend,getFilesDir().getAbsolutePath());
                    if (r==0) stage("PASS backend="+backend);
                    else stage("FAIL backend="+backend+" code="+r);
                } catch (Throwable e) {
                    stage("FAIL backend="+backend+" exception="+e.getClass().getName());
                    Log.e(TAG,"failure detail",e);
                }
            }
        },"sfaudio-synthetic-control").start();
    }
}
