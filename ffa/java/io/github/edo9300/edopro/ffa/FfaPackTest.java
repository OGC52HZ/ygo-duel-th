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
            int effect=900000002;long[] mechanics={0,0,2,0,0,0,0,0,3};
            Path script=root.resolve("script/c"+effect+".lua");Files.writeString(script,"-- synthetic proof fixture");
            String effectHash=hash(script), mechanical=FfaPack.mechanicsHash(effect,mechanics);
            String tested=m.replace(FfaPack.PROFILE,FfaPack.TESTED_PROFILE)+"file\tscript/c"+effect+".lua\t"+effectHash+"\ncard\t"+effect+"\nproof-report\t"+"0".repeat(64)+"\neffect\t"+effect+"\tSELF_DRAW_V1\t"+mechanical+"\t"+effectHash+"\t3,4\n";
            Files.writeString(manifest,tested);
            FfaPack q=new FfaPack(root.toFile());
            check(q.permitted(effect,mechanics),"tested exact effect allowed");
            long[] changed=mechanics.clone();changed[3]=100;
            check(!q.permitted(effect,changed),"effect mechanics mismatch denied");
            changed=mechanics.clone();changed[0]=900000001;
            check(!q.permitted(effect,changed),"effect alias denied");
            changed=mechanics.clone();changed[8]=257;
            check(!q.permitted(effect,changed),"effect scope denied");
            check(!q.permitted(900000003,mechanics),"unproven effect denied");
            Files.writeString(manifest,tested.replace("3,4","3"));reject(root);
            Files.writeString(manifest,tested.replace("SELF_DRAW_V1","UNKNOWN"));reject(root);
            Files.writeString(manifest,tested.replace(effectHash,"0".repeat(64)));reject(root);
            Files.writeString(manifest,tested.replace(FfaPack.TESTED_PROFILE,FfaPack.PROFILE));reject(root);
            Files.writeString(manifest,tested.replace("effect\t"+effect,"effect\t900000003"));reject(root);
            // V2 dependency gate is independent of the V1 proof and must not broaden V1.
            int extra=900000003;long[] extraMeta={0,0,8193,2600,800,6,1,1,3};
            Path extraScript=root.resolve("script/c"+extra+".lua");Files.writeString(extraScript,"-- synthetic summon fixture");
            int otherNormal=900000004;
            String v2=m.replace(FfaPack.PROFILE,FfaPack.TESTED_PROFILE_V2)+"proof-report\t"+"0".repeat(64)+"\nfile\tscript/c"+extra+".lua\t"+hash(extraScript)+"\ncard\t"+extra+"\ncard\t"+otherNormal+"\neffect\t"+extra+"\tSYNCHRO_NORMAL_BOSS_V2\t"+FfaPack.mechanicsHash(extra,extraMeta)+"\t"+hash(extraScript)+"\t3,4\t900000001,900000004\n";
            Files.writeString(manifest,v2);
            FfaPack v=new FfaPack(root.toFile());
            check(v.permitted(extra,extraMeta),"V2 exact Extra proof denied");
            check(Arrays.equals(v.required(extra),new int[]{900000001,900000004}),"V2 dependencies");
            Files.writeString(manifest,v2.replace("card\t"+otherNormal+"\n",""));reject(root);
            Files.writeString(manifest,v2.replace("900000001,900000004","900000001"));reject(root);
            Files.writeString(manifest,v2.replace("900000001,900000004","900000001,900000001"));reject(root);
            Files.writeString(manifest,v2.replace(FfaPack.TESTED_PROFILE_V2,FfaPack.TESTED_PROFILE));reject(root);
            int v3id=900000005;long[] v3meta={0,0,4,0,0,0,0,0,3};
            Path v3script=root.resolve("script/c"+v3id+".lua");Files.writeString(v3script,"-- synthetic V3 fixture");
            String v3=m.replace(FfaPack.PROFILE,FfaPack.TESTED_PROFILE_V3)+"proof-report\t"+"0".repeat(64)+"\nfile\tscript/c"+v3id+".lua\t"+hash(v3script)+"\ncard\t"+v3id+"\neffect\t"+v3id+"\tREMOTE_CHAIN_BOUNCE_V3\t"+FfaPack.mechanicsHash(v3id,v3meta)+"\t"+hash(v3script)+"\t3,4\t-\n";
            Files.writeString(manifest,v3);FfaPack vv=new FfaPack(root.toFile());
            check(vv.permitted(v3id,v3meta),"V3 exact proof denied");
            check(vv.required(v3id).length==0,"V3 unrequired dependency");
            long[] changedV3=v3meta.clone();changedV3[2]=33;
            check(!vv.permitted(v3id,changedV3),"V3 changed mechanics accepted");
            Files.writeString(manifest,v3.replace(FfaPack.TESTED_PROFILE_V3,FfaPack.TESTED_PROFILE_V2));reject(root);
            Files.writeString(manifest,v3.replace("REMOTE_CHAIN_BOUNCE_V3","ONE_OPPONENT_DIAGNOSTIC_V3"));reject(root);
            Files.writeString(manifest,v3.replace("3,4\t-","3,4\t900000001"));reject(root);
            int v4id=900000006;long[] v4meta={0,0,33,1000,500,3,1,1,3};
            Path v4script=root.resolve("script/c"+v4id+".lua");Files.writeString(v4script,"-- synthetic search fixture");
            String v4=m.replace(FfaPack.PROFILE,FfaPack.TESTED_PROFILE_V4)+"proof-report\t"+"0".repeat(64)+"\nfile\tscript/c"+v4id+".lua\t"+hash(v4script)+"\ncard\t"+v4id+"\neffect\t"+v4id+"\tATK_GRAVE_SEARCH_V4\t"+FfaPack.mechanicsHash(v4id,v4meta)+"\t"+hash(v4script)+"\t3,4\t900000001\n";
            Files.writeString(manifest,v4);FfaPack vvv=new FfaPack(root.toFile());
            check(vvv.permitted(v4id,v4meta)&&Arrays.equals(vvv.required(v4id),new int[]{900000001}),"V4 proof/dependency denied");
            Files.writeString(manifest,v4.replace(FfaPack.TESTED_PROFILE_V4,FfaPack.TESTED_PROFILE_V3));reject(root);
            Files.writeString(manifest,v4.replace("3,4\t900000001","3,4\t-"));reject(root);
            Files.writeString(manifest,v4.replace("ATK_GRAVE_SEARCH_V4","ONE_OPPONENT_DIAGNOSTIC_V4"));reject(root);
            System.out.println("PASS FFA pack pins, checksums, V1/V2/V3/V4 exact proof whitelist and material dependency rejection");
        }finally{try(java.util.stream.Stream<Path> s=Files.walk(root)){for(Path p:(Iterable<Path>)s.sorted(Comparator.reverseOrder())::iterator)Files.delete(p);}}
    }
}
