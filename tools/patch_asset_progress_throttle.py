#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Candidate: coalesce AssetCopy UI updates; leave native copying and preservation policy unchanged."""
import argparse,pathlib,subprocess,tempfile,shutil

THROTTLE=r'''package io.github.edo9300.edopro;
/** Monotonic, per-copy progress notifications; initial and completed progress always visible. */
final class AssetProgressThrottle {
    static final long MIN_INTERVAL_MS = 125L;
    private long previous;
    private boolean initialized;
    boolean shouldPublish(long now, int done, int total) {
        if(done<0 || total<0 || done>total) throw new IllegalArgumentException("invalid progress");
        if(!initialized || done==0 || done==total || now<previous || now-previous>=MIN_INTERVAL_MS) {
            initialized=true;previous=now;return true;
        }
        return false;
    }
}
'''
TEST=r'''package io.github.edo9300.edopro;
public final class AssetProgressThrottleTest {
    static int n;
    static void yes(boolean b) { n++; if(!b)throw new AssertionError("assertion "+n); }
    public static void main(String[] args) {
        AssetProgressThrottle p=new AssetProgressThrottle();
        yes(p.shouldPublish(1000,0,52000));
        yes(!p.shouldPublish(1001,1,52000));
        yes(!p.shouldPublish(1124,100,52000));
        yes(p.shouldPublish(1125,101,52000));
        yes(!p.shouldPublish(1249,5000,52000));
        yes(p.shouldPublish(1250,51000,52000));
        yes(p.shouldPublish(1251,52000,52000));
        yes(new AssetProgressThrottle().shouldPublish(0,0,0));
        yes(p.shouldPublish(900,10,20));
        int emitted=0;
        p=new AssetProgressThrottle();
        for(int i=0;i<=52000;i++) if(p.shouldPublish(i/100,i,52000))emitted++;
        yes(emitted==6);
        for(int[] bad:new int[][]{{-1,20},{21,20},{0,-1}}) {
          try { p.shouldPublish(1000,bad[0],bad[1]); throw new AssertionError("accepted invalid"); }
          catch(IllegalArgumentException expected) { yes(true); }
        }
        System.out.println("PASS "+n+" host progress throttle assertions, 52001 events coalesced to "+emitted);
    }
}
'''
def once(s,old,new,label):
    if s.count(old)!=1:raise ValueError(f"Unexpected pinned anchor {label}: {s.count(old)}")
    return s.replace(old,new,1)
def patch(root):
    path=root/"src/main/java/io.github.edo9300.edopro/AssetCopy.java"
    s=path.read_text(encoding="utf8")
    s=once(s,"import java.util.Vector;","import java.util.Vector;\nimport java.util.HashSet;\nimport android.os.SystemClock;","imports")
    s=once(s,'\t\tboolean m_copy_started = false;\n\t\tString m_Foldername = "media";\n\t\tVector<String> m_foldernames;', '\t\tHashSet<String> m_foldernames;',"remove cross-thread mutable UI state")
    s=once(s,"m_foldernames = new Vector<>();","m_foldernames = new HashSet<>();","folder membership")
    s=once(s,"\t\t\t// build lists from prepared data","\t\t\tfinal long copyStart = SystemClock.elapsedRealtime();\n\t\t\tpublishProgress(0, -1);\n\t\t\t// build lists from prepared data","scanning notice")
    s=once(s,'''\t\t\t// doing work
\t\t\tm_copy_started = m_tocopy.size() > 0;
\t\t\trunOnUiThread(() -> m_ProgressBar.setMax(m_tocopy.size()));

\t\t\tfor (int i = 0; i < m_tocopy.size(); i++) {
\t\t\t\tString filename = m_tocopy.get(i);
\t\t\t\tString full_source_filename = isUpdate ? "update/" + filename : "defaults/" + filename;
\t\t\t\tpublishProgress(i);
\t\t\t\tif (copyAsset(full_source_filename, workingDir + "/" + filename))
\t\t\t\t\tLog.v("AssetCopy", "Copied file: " + m_tocopy.get(i));
\t\t\t\telse
\t\t\t\t\treturn "Failed to copy: " + filename;
\t\t\t}''','''\t\t\t// Batch UI notifications by elapsed time, not file count. Copy success/failure stays synchronous.
\t\t\tfinal int total = m_tocopy.size();
\t\t\tfinal AssetProgressThrottle throttle = new AssetProgressThrottle();
\t\t\tthrottle.shouldPublish(SystemClock.elapsedRealtime(), 0, total);
\t\t\tpublishProgress(0, total);
\t\t\tint updates = 1;
\t\t\tfor (int i = 0; i < total; i++) {
\t\t\t\tString filename = m_tocopy.get(i);
\t\t\t\tString full_source_filename = isUpdate ? "update/" + filename : "defaults/" + filename;
\t\t\t\tif (!copyAsset(full_source_filename, workingDir + "/" + filename))
\t\t\t\t\treturn "Failed to copy: " + filename;
\t\t\t\tif (throttle.shouldPublish(SystemClock.elapsedRealtime(), i + 1, total)) {
\t\t\t\t\tpublishProgress(i + 1, total);
\t\t\t\t\tupdates++;
\t\t\t\t}
\t\t\t}
\t\t\tLog.i("AssetCopy", "GTO_COPY_PROGRESS files=" + total + " updates=" + updates + " elapsedMs=" + (SystemClock.elapsedRealtime() - copyStart));''',"copy loop")
    s=once(s,'''\t\tprotected void onProgressUpdate(Integer... progress) {
\t\t\tif (m_copy_started) {
\t\t\t\tString todisplay = m_tocopy.get(progress[0]);
\t\t\t\tm_ProgressBar.setProgress(progress[0]);
\t\t\t\tm_Filename.setText(todisplay);
\t\t\t} else {
\t\t\t\tString todisplay = m_Foldername;
\t\t\t\tString full_text = "scanning " + todisplay + " ...";
\t\t\t\tm_Filename.setText(full_text);
\t\t\t}
\t\t}''','''\t\tprotected void onProgressUpdate(Integer... progress) {
\t\t\tint done = progress[0], total = progress[1];
\t\t\tif (total < 0) {
\t\t\t\tm_ProgressBar.setIndeterminate(true);
\t\t\t\tm_Filename.setText("กำลังตรวจสอบไฟล์เกม...");
\t\t\t\treturn;
\t\t\t}
\t\t\tm_ProgressBar.setIndeterminate(false);
\t\t\tm_ProgressBar.setMax(Math.max(1, total));
\t\t\tm_ProgressBar.setProgress(total == 0 ? 1 : done);
\t\t\tint pct = total == 0 ? 100 : (int) ((100L * done) / total);
\t\t\tm_Filename.setText("กำลังเตรียมข้อมูลเกม " + done + "/" + total + " (" + pct + "%)");
\t\t}''',"progress callback")
    s=once(s,'''\t\t\t\t\t/* store information and update gui */
\t\t\t\t\tif (isUpdate)
\t\t\t\t\t\tm_Foldername = "update/" + current_path;
\t\t\t\t\telse
\t\t\t\t\t\tm_Foldername = "defaults/" + current_path;
\t\t\t\t\tpublishProgress(0);
\t\t\t\t\t/* open file in order to check if it's a folder */
\t\t\t\t\tmakeDirectory(FlashPath);''','''\t\t\t\t\t/* Scanning status was already published; create each known directory once. */''',"scan duplicate directory and progress")
    # Existing file-copy failure detection, manifest readiness and file preservation remain.
    assert "AssetCopyPolicy.keepExisting" in s and "AssetCopyPolicy.requiredReady" in s
    assert 'return "Failed to copy: " + filename;' in s
    assert s.count("publishProgress(")==3
    assert "m_copy_started" not in s and "m_Foldername" not in s
    # Keep the helper inside the already-tracked Activity compilation unit.
    # The first candidate build could not resolve the late-added separate Java file.
    nested=THROTTLE.split("\n",2)[2].replace("final class AssetProgressThrottle","static final class AssetProgressThrottle",1)
    assert "package " not in nested
    s=once(s,"public class AssetCopy extends Activity {","public class AssetCopy extends Activity {\n"+nested,"nested progress helper")
    path.write_text(s,encoding="utf8")
    print("PASS source-only AssetCopy progress batching and hash-set directory membership; native copy policy unchanged")
def test():
    with tempfile.TemporaryDirectory() as t:
        p=pathlib.Path(t);(p/"AssetProgressThrottle.java").write_text(THROTTLE);(p/"AssetProgressThrottleTest.java").write_text(TEST)
        compiler=["javac","--release","17"] if shutil.which("javac") else ["java","-m","jdk.compiler/com.sun.tools.javac.Main","-source","17","-target","17"]
        subprocess.run(compiler+["-d",t,str(p/"AssetProgressThrottle.java"),str(p/"AssetProgressThrottleTest.java")],check=True)
        subprocess.run(["java","-cp",t,"io.github.edo9300.edopro.AssetProgressThrottleTest"],check=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("upstream",nargs="?",type=pathlib.Path);p.add_argument("--self-test",action="store_true");a=p.parse_args()
    if a.self_test:test()
    if a.upstream:patch(a.upstream)
    if not (a.self_test or a.upstream):p.error("provide test or checkout")
