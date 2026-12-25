// SPDX-License-Identifier: AGPL-3.0-or-later
package io.github.edo9300.edopro.ffa;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.io.*;
import java.security.MessageDigest;
import java.util.*;

public final class FfaPackTest {
    static void check(boolean b,String m){if(!b)throw new AssertionError(m);}
    static String hash(Path p)throws Exception {StringBuilder b=new StringBuilder();for(byte x:MessageDigest.getInstance("SHA-256").digest(Files.readAllBytes(p)))b.append(String.format(Locale.ROOT,"%02x",x&255));return b.toString();}
    static void reject(Path root)throws Exception {try{new FfaPack(root.toFile());throw new AssertionError("Invalid pack accepted");}catch(IOException expected){}}
    public static void main(String[] args)throws Exception {
        Path root=Files.createTempDirectory("ffa-pack-test");
        try{
            Files.createDirectories(root.resolve("script"));
            Files.writeString(root.resolve("cards.cdb"),"synthetic fixture only");
            Files.writeString(root.resolve("script/constant.lua"),"-- fixture");
            Files.writeString(root.resolve("script/utility.lua"),"-- fixture");
            String m=String.join("\n",FfaPack.HEADER,"core\t"+FfaPack.CORE,"domain\t"+FfaPack.DOMAIN,"lua\t"+FfaPack.LUA,"scripts\t"+FfaPack.SCRIPTS,"profile\t"+FfaPack.PROFILE);
            for(String p:Arrays.asList("cards.cdb","script/constant.lua","script/utility.lua"))m+="\nfile\t"+p+"\t"+hash(root.resolve(p));
            m+="\ncard\t900000001\n";
            Path manifest=root.resolve("ffa-pack.tsv");Files.writeString(manifest,m);
            FfaPack p=new FfaPack(root.toFile());
            check(p.permitted(900000001,17,0,3),"normal allowed");
            check(!p.permitted(900000001,33,0,3),"effect denied");
            check(!p.permitted(900000001,0x1000011,0,3),"pendulum denied");
            check(!p.permitted(900000002,17,0,3),"unlisted ID denied");
            check(!p.permitted(900000001,17,900000002,3),"alias denied");
            check(!p.permitted(900000001,17,0,4608),"non OCG/TCG scope denied");
            check(p.script("utility.lua")!=null,"listed script");
            check(p.script("other.lua")==null,"unlisted script denied");
            Files.writeString(root.resolve("script/utility.lua"),"modified");
            reject(root);
            try{p.script("utility.lua");throw new AssertionError("changed script accepted");}catch(IOException expected){}
            Files.writeString(root.resolve("script/utility.lua"),"-- fixture");
            Files.writeString(manifest,m.replace(FfaPack.CORE,"bad"));reject(root);
            Files.writeString(manifest,m+"file\t../outside.lua\t"+"0".repeat(64)+"\n");reject(root);
            Files.writeString(manifest,m+"card\t900000001\n");reject(root);
            System.out.println("PASS FFA pack pins, checksums, normal-only whitelist, duplicate/traversal rejection");
        }finally{try(java.util.stream.Stream<Path> s=Files.walk(root)){for(Path p:(Iterable<Path>)s.sorted(Comparator.reverseOrder())::iterator)Files.delete(p);}}
    }
}
