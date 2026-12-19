// SPDX-License-Identifier: AGPL-3.0-or-later
package io.github.edo9300.edopro;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;

/** Data-only SAF transfers into the private copy. Never overwrite an existing deck/replay. */
public final class GameFileTransfer {
    private GameFileTransfer(){}
    public static String directory(String name)throws IOException{
        if(name==null||name.isEmpty()||name.length()>180||name.startsWith(".")||name.contains("/")||name.contains("\\")||name.contains(":")||name.chars().anyMatch(c->c<32||c==127))
            throw new IOException("Unsafe filename");
        String low=name.toLowerCase(Locale.ROOT);
        if(low.endsWith(".ydk"))return "deck";
        if(low.endsWith(".yrp")||low.endsWith(".yrpx"))return "replay";
        throw new IOException("Select .ydk, .yrp or .yrpX");
    }
    public static long limit(String dir){return dir.equals("deck")?1024L*1024:128L*1024*1024;}
    public static void bounded(InputStream in,OutputStream out,long max)throws IOException{
        if(in==null||out==null)throw new IOException("Unable to open document");
        byte[] b=new byte[65536];long n=0;int got;
        while((got=in.read(b))!=-1){n+=got;if(n>max)throw new IOException("Document too large");out.write(b,0,got);}
        if(n==0)throw new IOException("Empty file");
    }
    private static void validate(File f,String dir)throws IOException{
        if(dir.equals("replay")){
            byte[] magic=new byte[4];
            try(DataInputStream in=new DataInputStream(new FileInputStream(f))){in.readFully(magic);}
            String s=new String(magic,StandardCharsets.US_ASCII);
            if(!s.equals("yrp1")&&!s.equals("yrpX"))throw new IOException("Invalid replay header");
        }else{
            boolean main=false,section=false;int cards=0;
            try(BufferedReader r=new BufferedReader(new InputStreamReader(new FileInputStream(f),StandardCharsets.UTF_8))){
                String l;while((l=r.readLine())!=null){
                    l=l.trim();if(l.startsWith("\ufeff"))l=l.substring(1);
                    if(l.equals("#main")){main=true;section=true;continue;}
                    if(l.equals("#extra")||l.equals("!side")){section=true;continue;}
                    if(l.isEmpty()||l.startsWith("#")||l.startsWith("!"))continue;
                    if(!section||!l.matches("[0-9]{1,10}"))throw new IOException("Invalid YDK format");
                    long id=Long.parseLong(l);if(id<1||id>0xffffffffL||++cards>5000)throw new IOException("Invalid card ID/count");
                }
            }
            if(!main||cards==0)throw new IOException("Missing YDK main/cards");
        }
    }
    public static File importFile(File root,String name,InputStream in)throws IOException{
        String sub=directory(name);File dir=new File(root,sub).getCanonicalFile();
        if(!dir.getPath().startsWith(root.getCanonicalPath()+File.separator)||(!dir.isDirectory()&&!dir.mkdirs()))throw new IOException("Missing private directory");
        File tmp=File.createTempFile(".incoming-",".tmp",dir);
        try{
            try(OutputStream out=new FileOutputStream(tmp)){bounded(in,out,limit(sub));}
            validate(tmp,sub);
            int dot=name.lastIndexOf('.');
            for(int i=0;i<1000;i++){
                File dest=new File(dir,i==0?name:name.substring(0,dot)+" ("+i+")"+name.substring(dot));
                try{Files.move(tmp.toPath(),dest.toPath());return dest;}catch(FileAlreadyExistsException e){/* preserve existing file */}
            }
            throw new IOException("Too many files with same name");
        }finally{tmp.delete();}
    }
    public static File[] files(File root){
        List<File> all=new ArrayList<>();
        for(String sub:new String[]{"deck","replay"}){
            File[] listed=new File(root,sub).listFiles();if(listed==null)continue;
            for(File f:listed)try{if(f.isFile()&&directory(f.getName()).equals(sub)&&f.getCanonicalPath().startsWith(root.getCanonicalPath()+File.separator))all.add(f);}catch(IOException ignored){}
        }
        all.sort(Comparator.comparing(File::getName,String.CASE_INSENSITIVE_ORDER));
        return all.toArray(new File[0]);
    }
}
