// SPDX-License-Identifier: AGPL-3.0-or-later
package io.github.edo9300.edopro.ffa;
public final class NativeFfa {
    static { System.loadLibrary("dmgx_ffa"); }
    private NativeFfa() {}
    public interface Source {
        long[] readCard(int id);
        byte[] readScript(String name);
    }
    public static native long create(Source source,int seats,long[] seed,int[][] decks,int[][] extras);
    public static native int[] snapshot(long handle,int viewer);
    public static native int[] cues(long handle);
    public static native byte[] prompt(long handle,int viewer);
    public static native void respond(long handle,int seat,int sequence,byte[] response);
    public static native String error(long handle);
    public static native void close(long handle);
}

