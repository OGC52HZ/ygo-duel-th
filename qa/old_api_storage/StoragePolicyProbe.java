package io.github.edo9300.edopro;

import android.app.Activity;
import android.app.Instrumentation;
import android.content.Context;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.os.Build;
import android.os.Bundle;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.Arrays;

/** Isolated framework instrumentation, not the GTO native game. */
public final class StoragePolicyProbe extends Instrumentation {
    private static final String PACKAGE = "io.github.ogc52hz.gtoassetpolicyqa";
    private int expectedApi;
    private int checks;
    @Override public void onCreate(Bundle args) {
        super.onCreate(args);
        expectedApi = Integer.parseInt(args.getString("expect_api", "-1"));
        start();
    }
    private void check(boolean b, String what) {
        checks++;
        if (!b) throw new AssertionError(what);
    }
    private static void put(File f, String content) throws Exception {
        File parent = f.getParentFile();
        if (!parent.isDirectory() && !parent.mkdirs()) throw new AssertionError("mkdir");
        Files.write(f.toPath(), content.getBytes(StandardCharsets.UTF_8));
    }
    private static String get(File f) throws Exception {
        return new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8);
    }
    private int exactPolicySuite(File root) throws Exception {
        check(!root.exists(), "fresh synthetic root");
        AssetCopyPolicyTest.assertions = 0;
        AssetCopyPolicyTest.main(new String[] {root.getPath()});
        check(AssetCopyPolicyTest.assertions == 87, "exact source test assertion count");
        return AssetCopyPolicyTest.assertions;
    }
    @Override public void onStart() {
        Bundle result = new Bundle();
        try {
            Context ctx = getTargetContext();
            check(PACKAGE.equals(ctx.getPackageName()), "wrong QA package");
            check(Build.VERSION.SDK_INT == expectedApi, "wrong runtime API");
            PackageInfo pi = ctx.getPackageManager().getPackageInfo(PACKAGE, PackageManager.GET_PERMISSIONS);
            check(pi.requestedPermissions == null || pi.requestedPermissions.length == 0,
                  "fixture requested permission");
            File external = ctx.getExternalFilesDir("EDOPro");
            check(external != null && external.isDirectory() && external.canWrite(), "external app-owned path unavailable");
            File internal = new File(ctx.getFilesDir(), "EDOPro");
            check(internal.mkdirs() || internal.isDirectory(), "internal fallback path");
            check(internal.canWrite(), "internal fallback writable");
            int externalCount = exactPolicySuite(new File(external, "policy_external"));
            int internalCount = exactPolicySuite(new File(internal, "policy_internal"));
            // Cross-directory real Android filesystem state, same separation as patched app.
            File base = new File(external, "cross_volume_fixture");
            File mark = new File(ctx.getFilesDir(), "cross_volume_marker");
            File config = new File(base, "config/system.conf");
            File deck = new File(base, "deck/user.ydk");
            File replay = new File(base, "replay/user.yrp");
            File script = new File(base, "script");
            check(!mark.exists() && !base.exists(), "fresh cross-volume fixture");
            check(AssetCopyPolicy.mode(mark, base, 27) == AssetCopyPolicy.Mode.FIRST, "first");
            put(config, "QA user config"); put(deck, "QA user deck"); put(replay, "QA user replay");
            check(script.mkdirs(), "script dir");
            put(mark, "27");
            check(AssetCopyPolicy.mode(mark, base, 27) == AssetCopyPolicy.Mode.WARM, "warm");
            check(script.delete(), "remove exact empty fixture script directory");
            check(AssetCopyPolicy.mode(mark, base, 27) == AssetCopyPolicy.Mode.REPAIR, "repair");
            AssetCopyPolicy.markPending(mark, AssetCopyPolicy.Mode.REPAIR);
            check("pending".equals(get(mark)), "pending bytes");
            check(script.mkdirs(), "restore script directory");
            check(AssetCopyPolicy.mode(mark, base, 27) == AssetCopyPolicy.Mode.RECOVERY, "recover after interrupted repair");
            boolean preserve = AssetCopyPolicy.preserveExisting(AssetCopyPolicy.Mode.RECOVERY);
            check(AssetCopyPolicy.keepExisting(preserve, "config/system.conf", config), "config decision");
            check(AssetCopyPolicy.keepExisting(preserve, "deck/user.ydk", deck), "deck decision");
            check(AssetCopyPolicy.keepExisting(preserve, "replay/user.yrp", replay), "replay decision");
            check("QA user config".equals(get(config)), "config bytes");
            check("QA user deck".equals(get(deck)), "deck bytes");
            check("QA user replay".equals(get(replay)), "replay bytes");
            check(AssetCopyPolicy.requiredReady(base), "ready after restored required directory");
            put(mark, "27");
            check(AssetCopyPolicy.mode(mark, base, 27) == AssetCopyPolicy.Mode.WARM, "warm after checkpoint");
            result.putString("status", "PASS");
            result.putInt("api", Build.VERSION.SDK_INT);
            result.putString("abi", Arrays.toString(Build.SUPPORTED_ABIS));
            result.putInt("external_assertions", externalCount);
            result.putInt("internal_assertions", internalCount);
            result.putInt("cross_and_setup_assertions", checks);
            result.putString("scope", "Android framework policy only, no native client or actual AssetCopy worker");
            finish(Activity.RESULT_OK, result);
        } catch (Exception | AssertionError e) {
            result.putString("status", "FAIL");
            result.putString("error", e instanceof AssertionError ? String.valueOf(e.getMessage()) : e.getClass().getSimpleName());
            finish(Activity.RESULT_CANCELED, result);
        }
    }
}
