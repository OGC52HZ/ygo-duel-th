// SPDX-License-Identifier: AGPL-3.0-or-later
package io.github.edo9300.edopro;
import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.zip.*;

public final class ZipGameImportTest {
    static int tests;
    static void check(boolean b,String m){tests++;if(!b)throw new AssertionError(m);}
    static byte[] zip(Map<String,byte[]> files)throws IOException{
        ByteArrayOutputStream out=new ByteArrayOutputStream();
        try(ZipOutputStream z=new ZipOutputStream(out)) {
            for(var f:files.entrySet()){z.putNextEntry(new ZipEntry(f.getKey()));z.write(f.getValue());z.closeEntry();}
        }return out.toByteArray();
    }
    static byte[] text(String s)throws Exception{return s.getBytes("UTF-8");}
    static File stage()throws IOException{return Files.createTempDirectory("dmgx-ziptest").toFile();}
    static void invalid(Map<String,byte[]> m,boolean voice) throws Exception {
        File dir=stage();boolean blocked=false;
        try {ZipGameImport.extract(new ByteArrayInputStream(zip(m)),dir,voice);}
        catch(IOException e){blocked=true;}finally{ZipGameImport.deleteStage(dir);}
        check(blocked,"invalid archive rejected");
    }
    public static void main(String[] args)throws Exception{
        Map<String,byte[]> game=new LinkedHashMap<>();
        game.put("EDOPro/expansions/cards.cdb",text("SQLite format 3\0"));
        game.put("EDOPro/config/strings.conf",text("Thai"));
        game.put("EDOPro/deck/เด็คทดสอบ.ydk",text("#main"));
        game.put("EDOPro/script/test.lua",text("--fixture"));
        game.put("EDOPro/textures/demo.png",new byte[]{1});
        game.put("EDOPro/libocgcorev8.so",text("untrusted"));
        game.put("EDOPro/WindBot/evil.dll",text("untrusted"));
        game.put("EDOPro/repositories/.git/config",text("untrusted"));
        File dir=stage();
        try{
            var result=ZipGameImport.extract(new ByteArrayInputStream(zip(game)),dir,false);
            check(result.accepted==5,"game data files only");
            check(result.skipped==3,"native and hidden files skipped");
            check(new File(dir,"deck/เด็คทดสอบ.ydk").isFile(),"Thai filename");
            check(!new File(dir,"libocgcorev8.so").exists(),"no replacement core");
            check(!new File(dir,"WindBot/evil.dll").exists(),"no native WindBot");
            check(!new File(dir,"repositories/.git/config").exists(),"no hidden git");
        }finally{ZipGameImport.deleteStage(dir);}
        invalid(Map.of("../outside",text("bad")),false);
        invalid(Map.of("EDOPro/../outside",text("bad")),false);
        invalid(Map.of("/absolute",text("bad")),false);
        invalid(Map.of("EDOPro\\script\\evil",text("bad")),false);
        invalid(Map.of("sound/voice/self/../../outside.wav",text("bad")),true);
        invalid(Map.of("sound/voice/voice.wav",text("1"),"sound/voice/voice.WAV",text("2"),"sound/voice/voice.ogg",text("3"),"sound/voice/voice.wav/",text("4")),false);
        invalid(Map.of("config/strings.conf",text("incomplete")),false);
        File first=stage(), second=stage();
        try {
            var result=ZipGameImport.extract(new ByteArrayInputStream(zip(Map.of(
                "sound/phase_dp.wav",text("clip"),
                "sound/voice/opponent/phase_ep.wav",text("clip"),
                "sound/phase.wav",text("stock"),
                "textures/bg.png",text("other")))),first,true);
            check(result.accepted==2,"legacy and new voice names accepted");
            check(result.skipped==2,"unrelated assets skipped");
            check(new File(first,"phase_dp.wav").isFile(),"legacy phase maps to voice directory");
            check(new File(first,"opponent/phase_ep.wav").isFile(),"side-specific file");
            Files.write(new File(second,"phase_dp.wav").toPath(),text("new"));
            ZipGameImport.mergeMissing(first,second);
            check(Files.readString(new File(second,"phase_dp.wav").toPath()).equals("new"),"new clip wins");
            check(new File(second,"opponent/phase_ep.wav").isFile(),"unreplaced previous clip retained");
        }finally{ZipGameImport.deleteStage(first);ZipGameImport.deleteStage(second);}
        dir=stage();
        try {
            var locale=ZipGameImport.extractLocale(new ByteArrayInputStream(zip(Map.of(
                "EDOPro/config/languages/Thai/cardsTH.cdb",text("SQLite format 3\0"),
                "EDOPro/config/languages/Thai/strings.conf",text("Thai menu"),
                "EDOPro/expansions/cardsTH.cdb",text("incorrect install path")))),dir);
            check(locale.accepted==2&&locale.skipped==1,"locale installs texts under Thai only");
            check(new File(dir,"cardsTH.cdb").isFile(),"locale database staged");
        }finally{ZipGameImport.deleteStage(dir);}
        dir=stage();
        try{
            var skin=ZipGameImport.extractSkin(new ByteArrayInputStream(zip(Map.of(
                "skin/Neon Test/skin.xml",text("<skin/>"),
                "skin/Neon Test/textures/bg.png",new byte[]{1},
                "skin/Neon Test/install.sh",text("blocked"),
                "config/system.conf",text("blocked")))),dir);
            check(skin.accepted==2&&skin.skipped==2,"skin data only");
            check(new File(dir,"Neon Test/skin.xml").isFile(),"skin ready for private import");
            check(!new File(dir,"Neon Test/install.sh").exists(),"no skin executable");
        }finally{ZipGameImport.deleteStage(dir);}
        dir=stage();
        try{
            byte[] deck=text("#created by CI\n#main\n12345\n#extra\n!side\n");
            File f=GameFileTransfer.importFile(dir,"เด็ค.ydk",new ByteArrayInputStream(deck));
            check(f.getName().equals("เด็ค.ydk"),"SAF deck import");
            File f2=GameFileTransfer.importFile(dir,"เด็ค.ydk",new ByteArrayInputStream(deck));
            check(!f2.equals(f)&&f.exists()&&f2.exists(),"duplicate name creates copy");
            File replay=GameFileTransfer.importFile(dir,"test.yrpX",new ByteArrayInputStream(text("yrpX-test")));
            check(replay.getParentFile().getName().equals("replay"),"replay import");
            check(GameFileTransfer.files(dir).length==3,"private deck/replay export listing");
            for(String name:new String[]{"../bad.ydk","bad.so","bad.yrp","bad.ydk"}){
                boolean blocked=false;try{GameFileTransfer.importFile(dir,name,new ByteArrayInputStream(text("invalid")));}catch(IOException e){blocked=true;}
                check(blocked,"unsafe/invalid SAF file rejected");
            }
        }finally{ZipGameImport.deleteStage(dir);}
        System.out.println("PASS: "+tests+" ZIP and private-file assertions");
    }
}
