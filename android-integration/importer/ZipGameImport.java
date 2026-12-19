// SPDX-License-Identifier: AGPL-3.0-or-later
package io.github.edo9300.edopro;

import java.io.*;
import java.util.*;
import java.util.zip.*;

/** Read-only import from a user-selected local ZIP. Never takes a writable source handle. */
public final class ZipGameImport {
    private ZipGameImport() {}
    private static final long MAX_TOTAL = 12L * 1024 * 1024 * 1024;
    private static final long MAX_FILE = 512L * 1024 * 1024;
    private static final int MAX_ENTRIES = 250000;
    private static final Set<String> DIRS = new HashSet<>(Arrays.asList(
        "config","deck","expansions","fonts","lflists","pics","puzzles","replay",
        "repositories","script","skin","sound","textures","WindBot"));
    private static final Set<String> LEGACY = new HashSet<>(Arrays.asList(
        "nextturn.wav","opponent_turn.wav","phase_dp.wav","phase_sp.wav",
        "phase_m1.wav","phase_bp.wav","phase_m2.wav","phase_ep.wav"));
    public static final class Result {
        public int accepted, skipped;
        public long bytes;
    }
    /** A newly created private stage directory is required. */
    public static Result extract(InputStream input, File stage, boolean voiceOnly) throws IOException {
        return extractMode(input,stage,voiceOnly?1:0);
    }
    public static Result extractLocale(InputStream input,File stage)throws IOException{
        return extractMode(input,stage,2);
    }
    public static Result extractSkin(InputStream input,File stage)throws IOException{
        return extractMode(input,stage,3);
    }
    private static Result extractMode(InputStream input, File stage, int mode) throws IOException {
        if(input == null || !stage.isDirectory() || stage.list() == null || stage.list().length != 0)
            throw new IOException("Import stage must be empty");
        Result result = new Result();
        HashSet<String> seen = new HashSet<>();
        String root = stage.getCanonicalPath() + File.separator;
        byte[] buffer = new byte[65536];
        int entries = 0;
        long total = 0;
        try(ZipInputStream zip = new ZipInputStream(new BufferedInputStream(input))) {
            ZipEntry entry;
            while((entry = zip.getNextEntry()) != null) {
                if(++entries > MAX_ENTRIES) throw new IOException("Too many ZIP entries");
                String path = sanitize(entry.getName());
                String relative = select(path, mode);
                if(entry.isDirectory()) relative = null;
                File dest = null;
                OutputStream out = null;
                long size = 0;
                if(relative != null) {
                    if(!seen.add(relative.toLowerCase(Locale.ROOT))) throw new IOException("Duplicate file: " + relative);
                    dest = new File(stage, relative).getCanonicalFile();
                    if(!dest.getPath().startsWith(root)) throw new IOException("Invalid output");
                    File parent = dest.getParentFile();
                    if(!parent.isDirectory() && !parent.mkdirs()) throw new IOException("Cannot create directory");
                    if(dest.exists()) throw new IOException("Unexpected existing file");
                    out = new BufferedOutputStream(new FileOutputStream(dest));
                }
                try {
                    int amount;
                    // Read skipped entries too so expanded-size limits cannot be bypassed.
                    while((amount = zip.read(buffer)) != -1) {
                        size += amount; total += amount;
                        if(size > MAX_FILE || total > MAX_TOTAL) throw new IOException("ZIP exceeds import limit");
                        if(out != null) {
                            if(stage.getUsableSpace() < 64L*1024*1024) throw new IOException("Not enough phone storage");
                            out.write(buffer,0,amount);
                        }
                    }
                } finally { if(out != null) out.close(); }
                zip.closeEntry(); // ZipInputStream checks CRC.
                if(dest != null) {result.accepted++;result.bytes += size;}
                else result.skipped++;
            }
        }
        if(result.accepted == 0) throw new IOException("No supported files in ZIP");
        if(mode==0) {
            File cdb = new File(stage,"expansions/cards.cdb");
            if(!cdb.isFile()) cdb = new File(stage,"cards.cdb");
            if(!cdb.isFile() || !new File(stage,"config").isDirectory() ||
               !new File(stage,"script").isDirectory() || !new File(stage,"textures").isDirectory())
                throw new IOException("Select a full EDOPro data ZIP (cards.cdb, config, script, textures)");
            try(InputStream cdbStream = new FileInputStream(cdb)) {
                byte[] magic = new byte[16]; int got=0, read;
                while(got<16 && (read=cdbStream.read(magic,got,16-got))>0)got+=read;
                if(got!=16 || !Arrays.equals(magic,"SQLite format 3\0".getBytes("US-ASCII")))
                    throw new IOException("cards.cdb is not SQLite");
            }
        }
        if(mode==2){
            File cdb=new File(stage,"cardsTH.cdb");
            if(cdb.isFile()){
                try(InputStream in=new FileInputStream(cdb)){
                    byte[] m=new byte[16];int n=0,d;while(n<16&&(d=in.read(m,n,16-n))>0)n+=d;
                    if(n!=16||!Arrays.equals(m,"SQLite format 3\0".getBytes("US-ASCII")))throw new IOException("Invalid locale DB");
                }
            }
        }
        if(mode==3){
            File[] skins=stage.listFiles();
            if(skins==null||skins.length==0)throw new IOException("No skin directories");
            for(File dir:skins)if(!dir.isDirectory()||!new File(dir,"skin.xml").isFile())
                throw new IOException("Each skin must include skin.xml");
        }
        return result;
    }
    private static String sanitize(String name) throws IOException {
        if(name == null || name.isEmpty() || name.length()>4096 || name.startsWith("/") ||
           name.indexOf('\\')>=0 || name.indexOf(':')>=0 || name.indexOf('\0')>=0)
            throw new IOException("Invalid ZIP path");
        String path = name.endsWith("/") ? name.substring(0,name.length()-1) : name;
        String[] parts = path.split("/",-1);
        if(parts.length>30) throw new IOException("ZIP path too deep");
        for(String p:parts) if(p.isEmpty() || p.equals(".") || p.equals("..")) throw new IOException("Unsafe ZIP path");
        if(path.equals("EDOPro")) return "";
        if(path.startsWith("EDOPro/")) path=path.substring("EDOPro/".length());
        return path;
    }
    private static String select(String path, int mode) {
        if(path.isEmpty()) return null;
        String lower=path.toLowerCase(Locale.ROOT);
        for(String p:path.split("/")) if(p.startsWith(".") || p.equals("__MACOSX")) return null;
        if(mode==2){
            String prefix="config/languages/Thai/";
            if(!path.startsWith(prefix))return null;
            String rel=path.substring(prefix.length());
            return rel.equals("strings.conf")||rel.equals("cardsTH.cdb")?rel:null;
        }
        if(mode==3){
            if(!path.startsWith("skin/"))return null;
            String rel=path.substring(5);String[] seg=rel.split("/");
            if(seg.length<2||seg[0].length()>120)return null;
            String name=seg[seg.length-1].toLowerCase(Locale.ROOT);
            if(name.equals("skin.xml")&&seg.length==2)return rel;
            return name.matches(".*\\.(png|jpe?g|gif|txt)")?rel:null;
        }
        if(mode==1) {
            String rel=null;
            if(path.startsWith("sound/voice/")) rel=path.substring(12);
            // Previous 8-file pack uses legacy names directly beneath sound/.
            else if(path.startsWith("sound/") && LEGACY.contains(path.substring(6))) rel=path.substring(6);
            if(rel==null || !rel.matches("(?:(?:self|opponent)/)?[a-z0-9_]+\\.(wav|mp3|ogg|flac|opus)")) return null;
            return rel;
        }
        // Do not import native code, APKs, jars, executables, or third-party launch/install scripts.
        if(lower.matches(".*(?:\\.so(?:\\.[0-9]+)*|\\.dll|\\.dylib|\\.exe|\\.apk|\\.dex|\\.jar|\\.aar|\\.bat|\\.cmd|\\.sh|\\.ps1|\\.msi)$"))
            return null;
        int slash=path.indexOf('/');
        if(slash<0) return lower.endsWith(".cdb") || lower.equals("strings.conf") ? path : null;
        return DIRS.contains(path.substring(0,slash)) ? path : null;
    }
    // Add old, unmodified voice files to the NEW private stage. New names take priority.
    public static void mergeMissing(File old, File stage) throws IOException {
        File[] children=old.listFiles();
        if(children==null)throw new IOException("Cannot read previous voice folder");
        for(File child:children){
            if(child.getName().startsWith("."))continue;
            File dest=new File(stage,child.getName());
            if(child.isDirectory()){
                if(!dest.exists()&&!dest.mkdir())throw new IOException("Cannot create voice directory");
                if(!dest.isDirectory())throw new IOException("Voice path conflict");
                mergeMissing(child,dest);
            } else if(!dest.exists()) {
                try(InputStream in=new FileInputStream(child);OutputStream out=new FileOutputStream(dest)){
                    byte[] buf=new byte[65536];int n;while((n=in.read(buf))!=-1)out.write(buf,0,n);
                }
            }
        }
    }
    // Only private stage/backup directories passed by the activity. Never called on the source ZIP.
    public static void deleteStage(File path) {
        File[] files=path.listFiles();
        if(files!=null)for(File child:files)deleteStage(child);
        path.delete();
    }
}
