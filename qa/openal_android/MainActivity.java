package io.github.ogc52hz.audioqa;

import android.app.Activity;
import android.os.Bundle;
import android.system.Os;
import android.util.Log;
import android.widget.TextView;
import java.io.FileOutputStream;
import java.nio.charset.StandardCharsets;

public final class MainActivity extends Activity {
    private static final String TAG = "DMGX_OPENAL_QA";
    private static native int nativeRun(String backend);
    private void stage(String line) {
        Log.i(TAG, line);
        try (FileOutputStream out = openFileOutput("qa-status.txt", MODE_APPEND)) {
            out.write((line + "\n").getBytes(StandardCharsets.UTF_8));
        } catch (Exception e) { Log.e(TAG, "status file write failed", e); }
    }
    @Override public void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        stage("STAGE onCreate");
        TextView label = new TextView(this);
        label.setText("DMGX synthetic native audio test");
        setContentView(label);
        String backend = getIntent().getStringExtra("backend");
        if (!"null".equals(backend) && !"opensl".equals(backend)) {
            Log.e(TAG, "FAIL invalid backend");
            return;
        }
        final String choice = backend;
        stage("STAGE selected="+choice);
        new Thread(new Runnable() {
          @Override public void run() {
            try {
                stage("STAGE worker="+choice);
                // Set before loading the library; no alternative backend is allowed.
                Os.setenv("ALSOFT_DRIVERS", choice, true);
                Os.setenv("ALSOFT_LOGLEVEL", "3", true);
                stage("STAGE before_load="+choice);
                System.loadLibrary("dmgx_openal_qa");
                stage("STAGE after_load="+choice);
                int result = nativeRun(choice);
                if (result == 0) stage("PASS backend=" + choice);
                else stage("FAIL backend=" + choice + " code=" + result);
            } catch (Throwable t) {
                stage("FAIL backend=" + choice + " exception="+t.getClass().getName());
                Log.e(TAG, "failure detail", t);
            }
          }
        }, "openal-synthetic-control").start();
    }
}
