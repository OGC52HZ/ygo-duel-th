package io.github.ogc52hz.audioqa;

import android.app.Activity;
import android.os.Bundle;
import android.system.Os;
import android.util.Log;
import android.widget.TextView;

public final class MainActivity extends Activity {
    private static final String TAG = "DMGX_OPENAL_QA";
    private static native int nativeRun(String backend);
    @Override public void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        TextView label = new TextView(this);
        label.setText("DMGX synthetic native audio test");
        setContentView(label);
        String backend = getIntent().getStringExtra("backend");
        if (!"null".equals(backend) && !"opensl".equals(backend)) {
            Log.e(TAG, "FAIL invalid backend");
            return;
        }
        final String choice = backend;
        new Thread(new Runnable() {
          @Override public void run() {
            try {
                // Set before loading the library; no alternative backend is allowed.
                Os.setenv("ALSOFT_DRIVERS", choice, true);
                Os.setenv("ALSOFT_LOGLEVEL", "3", true);
                System.loadLibrary("dmgx_openal_qa");
                int result = nativeRun(choice);
                if (result == 0) Log.i(TAG, "PASS backend=" + choice);
                else Log.e(TAG, "FAIL backend=" + choice + " code=" + result);
            } catch (Throwable t) {
                Log.e(TAG, "FAIL backend=" + choice, t);
            }
          }
        }, "openal-synthetic-control").start();
    }
}
