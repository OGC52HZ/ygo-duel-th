// SPDX-License-Identifier: AGPL-3.0-or-later
package io.github.ogc52hz.gtoqa;

import android.app.Instrumentation;
import android.content.Context;
import android.content.Intent;
import android.graphics.Bitmap;
import android.os.Build;
import android.os.Bundle;
import android.os.SystemClock;
import android.system.Os;
import android.system.OsConstants;
import android.util.Log;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;
import androidx.test.uiautomator.UiDevice;
import org.junit.Test;
import org.junit.runner.RunWith;
import java.security.MessageDigest;
import java.util.Arrays;
import static org.junit.Assert.*;

/** Portable, provider-independent QA test of the authored local fixture only. */
@RunWith(AndroidJUnit4.class)
public final class GtoNativeSmokeTest {
    private static final String PKG="io.github.ogc52hz.dmgxduel";
    private static final String TAG="GTO_PHYSICAL_QA";
    private static final int W=1024,H=640;
    private final Instrumentation instrumentation=InstrumentationRegistry.getInstrumentation();
    private final UiDevice device=UiDevice.getInstance(instrumentation);
    private void report(String key, String value){
        Log.i(TAG,key+"="+value);
        Bundle b=new Bundle(); b.putString(key,value);instrumentation.sendStatus(0,b);
    }
    private Bitmap screen(){
        Bitmap raw=instrumentation.getUiAutomation().takeScreenshot();
        assertNotNull("Authorized test screen unavailable",raw);
        assertTrue("Native landscape viewport not observed",raw.getWidth()>raw.getHeight());
        Bitmap canonical=Bitmap.createScaledBitmap(raw,W,H,false);
        if(raw!=canonical)raw.recycle();
        return canonical;
    }
    private interface Predicate{boolean check(int r,int g,int b);}
    private int count(Bitmap b,int x0,int y0,int x1,int y1,Predicate p){
        int total=0;int[] row=new int[x1-x0];
        for(int y=y0;y<y1;y++){
            b.getPixels(row,0,row.length,x0,y,row.length,1);
            for(int col:row)if(p.check((col>>16)&255,(col>>8)&255,col&255))total++;
        }
        return total;
    }
    private int green(Bitmap b){return count(b,0,0,W,H,(r,g,v)->Math.abs(r-76)<=3&&Math.abs(g-158)<=3&&Math.abs(v-114)<=3);}
    private int magenta(Bitmap b,int x0,int y0,int x1,int y1){return count(b,x0,y0,x1,y1,(r,g,v)->r>200&&g<65&&v>135);}
    private boolean changelog(Bitmap b){int p=b.getPixel(350,258);int r=(p>>16)&255,g=(p>>8)&255,v=p&255;return v>r+40&&v>g+40;}
    private void tap(int x,int y){
        // The screen is a known authored test fixture; only its native UI is driven.
        int dx=Math.round(x*device.getDisplayWidth()/(float)W);
        int dy=Math.round(y*device.getDisplayHeight()/(float)H);
        assertEquals("Target native app no longer foreground",PKG,device.getCurrentPackageName());
        assertTrue("Ordinary UI click failed",device.click(dx,dy));
    }
    private String mask(Bitmap b,int x0,int y0,int x1,int y1)throws Exception{
        MessageDigest sha=MessageDigest.getInstance("SHA-256");
        for(int y=y0;y<y1;y++)for(int x=x0;x<x1;x++){
            int col=b.getPixel(x,y),r=(col>>16)&255,g=(col>>8)&255,v=col&255;
            sha.update((byte)((r>180&&g>180&&v<100)?1:0));
        }
        StringBuilder out=new StringBuilder();
        for(byte q:sha.digest())out.append(String.format("%02x",q&255));
        return out.toString();
    }
    @Test public void authoredTestHandSmoke() throws Exception{
        Context target=instrumentation.getTargetContext();
        assertEquals(PKG,target.getPackageName());
        assertTrue(Arrays.asList(Build.SUPPORTED_ABIS).contains("arm64-v8a"));
        report("device",Build.MANUFACTURER+" "+Build.MODEL+" SDK="+Build.VERSION.SDK_INT+" ABI="+Arrays.toString(Build.SUPPORTED_ABIS));
        report("page_size",String.valueOf(Os.sysconf(OsConstants._SC_PAGESIZE)));
        Intent launch=target.getPackageManager().getLaunchIntentForPackage(PKG);
        assertNotNull(launch);launch.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        long start=SystemClock.elapsedRealtime();target.startActivity(launch);
        long end=start+100000;int stable=0;Bitmap b=null;
        while(SystemClock.elapsedRealtime()<end){
            if(!PKG.equals(device.getCurrentPackageName())){SystemClock.sleep(1000);continue;}
            if(device.getDisplayWidth()<=device.getDisplayHeight()){SystemClock.sleep(1000);continue;}
            if(b!=null)b.recycle();b=screen();stable=green(b)>200000?stable+1:0;
            if(stable>=2)break;SystemClock.sleep(1000);
        }
        assertTrue("Authored native startup menu was not observed; collect actual platform logs",stable>=2);
        report("native_menu_ms",String.valueOf(SystemClock.elapsedRealtime()-start));
        report("viewport",device.getDisplayWidth()+"x"+device.getDisplayHeight());
        report("menu_green_pixels",String.valueOf(green(b)));
        if(changelog(b)){tap(562,367);SystemClock.sleep(2000);b.recycle();b=screen();assertFalse("Changelog did not close",changelog(b));}
        tap(510,385);SystemClock.sleep(3000);b.recycle();b=screen();
        int deck=magenta(b,0,0,W,H);report("deck_grid_magenta",String.valueOf(deck));assertTrue("Authored deck grid absent",deck>20000);
        tap(250,110);SystemClock.sleep(3000);end=SystemClock.elapsedRealtime()+60000;stable=0;int pixels=0;String lp="";
        while(SystemClock.elapsedRealtime()<end){
            assertEquals(PKG,device.getCurrentPackageName());b.recycle();b=screen();
            pixels=magenta(b,410,495,900,610);
            lp=mask(b,456,12,505,29);
            // Exact canonical baseline shape. On another viewport an inconclusive score
            // must be reviewed against the provider's own screenshots, not marked as pass.
            stable=pixels>=30000&&pixels<=34500&&lp.equals("5c1c75412919f3f48714ea02a5ccfcb981eb38d3d50b0989382433eaf3435086")?stable+1:0;
            if(stable>=2)break;SystemClock.sleep(1000);
        }
        report("test_hand_magenta",String.valueOf(pixels));report("test_hand_lp_mask",lp);
        assertTrue("Exact five-card Test Hand and LP8000 mask not observed",stable>=2);
        assertEquals(PKG,device.getCurrentPackageName());b.recycle();
        report("result","PASS authored native menu, deck grid, five-card hand and LP8000; not full release");
    }
}
