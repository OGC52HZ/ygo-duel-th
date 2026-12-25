package io.github.edo9300.edopro;

import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.regex.*;
import java.util.zip.*;

/** Local user-selected ZIP only. No networking, no paths extracted from entry names. */
final class PictureZipImport {
    static final String IMPORT_DIR = "dmgx-imported", STAGE_DIR = ".dmgx-import-staging";
    static final String COMPLETE = ".dmgx-complete";
    private static final Pattern FACE = Pattern.compile(
        "(?i)^(?:(?:ProjectIgnis|EDOPro)/)?(?:pics/)?([0-9]{1,10})\\.(png|jpe?g)$");
    private static final Pattern UUID_DIR = Pattern.compile("[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}");
    static final Limits PRODUCTION = new Limits(2L<<30, 2L<<30, 8L<<20, 60000, 30000);
    static final class Limits {
        final long compressed, expanded, entry;
        final int entries, images;
        Limits(long c,long e,long b,int n,int i) {
            if(c<=0 || e<=0 || b<=0 || n<=0 || i<=0) throw new IllegalArgumentException();
            compressed=c;expanded=e;entry=b;entries=n;images=i;
        }
    }
    interface Validator { boolean valid(File file, String extension) throws IOException; }
    interface Cancellation { boolean cancelled(); }
    interface Progress { void update(int imported, int entries); }
    static final class Result {
        int imported, existing, duplicate, invalid, ignored, entries;
        boolean committed;
        long expandedBytes;
    }
    static final class ImportCancelled extends IOException {
        ImportCancelled(){ super("cancelled"); }
    }
    private static class BoundedInput extends FilterInputStream {
        long count; final long limit;
        BoundedInput(InputStream in,long limit){super(in);this.limit=limit;}
        private void tally(int n)throws IOException{
            if(n>0 && (count+=n)>limit)throw new IOException("compressed limit");
        }
        @Override public int read()throws IOException{
            int x=in.read();if(x>=0)tally(1);return x;
        }
        @Override public int read(byte[] b,int o,int l)throws IOException{
            int n=in.read(b,o,l);tally(n);return n;
        }
        @Override public long skip(long n)throws IOException {
            byte[] b=new byte[8192];long done=0;
            while(done<n){int k=read(b,0,(int)Math.min(b.length,n-done));if(k<0)break;done+=k;}
            return done;
        }
    }
    static void checkCancel(Cancellation cancel)throws ImportCancelled {
        if(cancel.cancelled())throw new ImportCancelled();
    }
    static String safeName(String raw)throws IOException {
        if(raw==null || raw.isEmpty() || raw.length()>512 || raw.startsWith("/") ||
           raw.indexOf('\\')>=0 || raw.indexOf(':')>=0 || raw.indexOf('\0')>=0)
            throw new IOException("unsafe ZIP name");
        for(char c:raw.toCharArray())if(c<32 || c==127)throw new IOException("unsafe ZIP control");
        String s=raw.endsWith("/")?raw.substring(0,raw.length()-1):raw;
        if(s.isEmpty())throw new IOException("unsafe ZIP name");
        for(String x:s.split("/",-1))
            if(x.isEmpty() || x.equals(".") || x.equals(".."))throw new IOException("unsafe ZIP path");
        return s;
    }
    private static class Face {
        final long id;final String ext;
        Face(long i,String e){id=i;ext=e;}
        String name(){return Long.toString(id)+"."+ext;}
    }
    private static Face face(String path){
        Matcher m=FACE.matcher(path);if(!m.matches())return null;
        try{
            long id=Long.parseLong(m.group(1));if(id<=0 || id>0xffffffffL)return null;
            String ext=m.group(2).toLowerCase(Locale.ROOT);
            return new Face(id,ext.equals("png")?"png":"jpg");
        }catch(NumberFormatException ignored){return null;}
    }
    private static File childDir(File parent,String name,boolean create)throws IOException{
        File f=new File(parent,name);
        if(!f.exists() && create && !f.mkdir())throw new IOException("directory creation failed");
        if(!f.isDirectory() || !f.getCanonicalFile().equals(f.getAbsoluteFile()))
            throw new IOException("unsafe directory");
        return f;
    }
    private static void scan(File dir,Set<Long> ids,int[] scanned)throws IOException {
        if(!dir.isDirectory())return;
        File[] files=dir.listFiles();
        if(files==null)throw new IOException("cannot inspect existing images");
        for(File f:files){
            if(++scanned[0]>200000)throw new IOException("existing file count limit");
            Face a=face(f.getName());
            if(a!=null && f.isFile())ids.add(a.id);
        }
    }
    private static Set<Long> existingIds(File game,File pics,File imported)throws IOException{
        Set<Long> ids=new HashSet<>();int[] scanned={0};
        scan(pics,ids,scanned);
        File extra=new File(game,"expansions/pics");
        if(extra.isDirectory() && extra.getCanonicalFile().equals(extra.getAbsoluteFile()))scan(extra,ids,scanned);
        File[] dirs=imported.listFiles();
        if(dirs==null)throw new IOException("cannot inspect imports");
        for(File d:dirs)if(d.isDirectory() && UUID_DIR.matcher(d.getName()).matches() &&
                d.getCanonicalFile().equals(d.getAbsoluteFile()) && new File(d,COMPLETE).isFile())
            scan(d,ids,scanned);
        return ids;
    }
    private static void cleanStage(File stage){
        File[] files=stage.listFiles();
        if(files!=null)for(File f:files)try {
            // Only files in a freshly created staging directory; never recurse.
            if(!f.isDirectory())Files.deleteIfExists(f.toPath());
        }catch(IOException ignored){}
        try{Files.deleteIfExists(stage.toPath());}catch(IOException ignored){}
    }
    static Result run(File gameDir,InputStream raw,Validator validator,Cancellation cancel,
                      Progress progress,Limits limits)throws IOException{
        Objects.requireNonNull(raw);Objects.requireNonNull(validator);
        Objects.requireNonNull(cancel);Objects.requireNonNull(progress);
        File game=gameDir.getCanonicalFile();
        if(!game.isDirectory())throw new IOException("game directory missing");
        File pics=childDir(game,"pics",true);
        File imported=childDir(pics,IMPORT_DIR,true),staging=childDir(pics,STAGE_DIR,true);
        Set<Long> existing=existingIds(game,pics,imported),seen=new HashSet<>();
        String uuid=UUID.randomUUID().toString();
        File finalDir=new File(imported,uuid),stage=new File(staging,uuid);
        if(finalDir.exists() || !stage.mkdir())throw new IOException("unique staging unavailable");
        Result result=new Result();
        try {
            // Bound compressed transport as well as expanded bytes. Mark/reset only a buffer.
            try(BufferedInputStream buf=new BufferedInputStream(new BoundedInput(raw,limits.compressed))){
                buf.mark(4);int b1=buf.read(),b2=buf.read(),b3=buf.read(),b4=buf.read();buf.reset();
                if(b1!=0x50 || b2!=0x4b || b3!=3 || b4!=4)throw new IOException("not a nonempty ZIP");
                try(ZipInputStream zip=new ZipInputStream(buf)){
                    byte[] buffer=new byte[65536];ZipEntry e;
                    while((e=zip.getNextEntry())!=null){
                        checkCancel(cancel);
                        if(++result.entries>limits.entries)throw new IOException("entry count limit");
                        String name=safeName(e.getName());
                        if(e.getSize()>limits.entry)throw new IOException("entry size limit");
                        Face f=e.isDirectory()?null:face(name);
                        File out=null;
                        if(f!=null){
                            if(existing.contains(f.id))result.existing++;
                            else if(seen.contains(f.id))result.duplicate++;
                            else {
                                if(result.imported>=limits.images)throw new IOException("image count limit");
                                out=new File(stage,f.name());
                            }
                        }else if(!e.isDirectory())result.ignored++;
                        long entryBytes=0;
                        // Drain ignored entries with the same bounds: no unbounded closeEntry.
                        try(OutputStream sink=out==null?null:new BufferedOutputStream(Files.newOutputStream(
                                out.toPath(),StandardOpenOption.CREATE_NEW,StandardOpenOption.WRITE))){
                            int n;while((n=zip.read(buffer))!=-1){
                                checkCancel(cancel);
                                entryBytes+=n;result.expandedBytes+=n;
                                if(entryBytes>limits.entry || result.expandedBytes>limits.expanded)
                                    throw new IOException("expanded size limit");
                                if(sink!=null)sink.write(buffer,0,n);
                            }
                        }
                        zip.closeEntry(); // complete read verifies per-entry ZIP CRC
                        if(out!=null){
                            if(entryBytes>0 && validator.valid(out,f.ext)){
                                seen.add(f.id);result.imported++;
                            }else{
                                result.invalid++;Files.deleteIfExists(out.toPath());
                            }
                        }
                        if(result.entries%100==0)progress.update(result.imported,result.entries);
                    }
                }
            }
            checkCancel(cancel);
            if(result.entries==0)throw new IOException("empty ZIP");
            if(result.imported>0){
                Files.write(new File(stage,COMPLETE).toPath(),new byte[]{'1'},
                        StandardOpenOption.CREATE_NEW,StandardOpenOption.WRITE);
                checkCancel(cancel);
                if(finalDir.exists())throw new IOException("destination already exists");
                // Unique directory, same app-specific volume, atomic exposure of complete set.
                // No fallback copy/overwrite when atomic move is unsupported.
                Files.move(stage.toPath(),finalDir.toPath(),StandardCopyOption.ATOMIC_MOVE);
                result.committed=true;
            }
            return result;
        }finally{
            if(!result.committed)cleanStage(stage);
        }
    }
}
