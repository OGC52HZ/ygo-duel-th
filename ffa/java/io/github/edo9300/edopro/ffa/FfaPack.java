// SPDX-License-Identifier: AGPL-3.0-or-later
package io.github.edo9300.edopro.ffa;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.security.*;
import java.util.*;

/** Read-only compatibility contract. Experimental v1 rejects all non-normal or Pendulum cards. */
public final class FfaPack {
    public static final String HEADER="DMGX_FFA_PACK_V1";
    public static final String CORE="efc21aa433b88cd35b7c37db4072a35c58d9d435";
    public static final String DOMAIN="1e6940f98bc866483bb5dc6dabf7648849ac97e8";
    public static final String LUA="75ea9ccbea7c4886f30da147fb67b693b2624c26";
    public static final String SCRIPTS="5caccbf54d7d27b5208bef3b7bf49936eafc203c";
    public static final String PROFILE="NORMAL_ONLY_V1";
    private final File root;
    private final Map<String,String> hashes=new TreeMap<>();
    private final Set<Integer> cardIds=new TreeSet<>();
    public final byte[] fingerprint;
    private static MessageDigest digest() {
        try{return MessageDigest.getInstance("SHA-256");}catch(NoSuchAlgorithmException e){throw new AssertionError(e);}
    }
    private static String hex(byte[] b){StringBuilder s=new StringBuilder();for(byte x:b)s.append(String.format(Locale.ROOT,"%02x",x&255));return s.toString();}
    private static byte[] bounded(File f,long max)throws IOException{
        if(!f.isFile()||f.length()>max)throw new IOException("Missing or too large: "+f.getName());
        try(InputStream in=new FileInputStream(f);ByteArrayOutputStream out=new ByteArrayOutputStream()){
            byte[] b=new byte[32768];int n;while((n=in.read(b))!=-1){if(out.size()+n>max)throw new IOException("Pack file exceeds bound");out.write(b,0,n);}return out.toByteArray();
        }
    }
    public FfaPack(File directory)throws IOException {
        root=directory.getCanonicalFile();
        byte[] manifest=bounded(file("ffa-pack.tsv"),4L*1024*1024);
        fingerprint=digest().digest(manifest);
        List<String> lines=Arrays.asList(new String(manifest,StandardCharsets.UTF_8).split("\\r?\\n"));
        List<String> prefix=Arrays.asList(HEADER,"core\t"+CORE,"domain\t"+DOMAIN,"lua\t"+LUA,"scripts\t"+SCRIPTS,"profile\t"+PROFILE);
        if(lines.size()<prefix.size()||!lines.subList(0,prefix.size()).equals(prefix))throw new IOException("FFA pack version or profile mismatch");
        for(int i=prefix.size();i<lines.size();i++){
            String[] p=lines.get(i).split("\\t",-1);
            if(p.length==3&&p[0].equals("file")&&p[2].matches("[0-9a-f]{64}")&&
                (p[1].equals("cards.cdb")||p[1].equals("config/languages/Thai/cardsTH.cdb")||p[1].matches("script/[A-Za-z0-9_+.-]+[.]lua"))){
                if(hashes.putIfAbsent(p[1],p[2])!=null)throw new IOException("Duplicate file");
            }else if(p.length==2&&p[0].equals("card")&&p[1].matches("[1-9][0-9]{0,9}")){
                try{if(!cardIds.add(Integer.parseInt(p[1])))throw new IOException("Duplicate ID");}catch(NumberFormatException e){throw new IOException("Invalid ID",e);}
            }else throw new IOException("Unknown manifest row");
        }
        if(!hashes.containsKey("cards.cdb")||!hashes.containsKey("script/constant.lua")||!hashes.containsKey("script/utility.lua")||cardIds.isEmpty())throw new IOException("Incomplete pack");
        for(String p:hashes.keySet())verify(p);
    }
    public File file(String path)throws IOException{
        File f=new File(root,path).getCanonicalFile();
        if(!f.getPath().startsWith(root.getPath()+File.separator))throw new IOException("Invalid pack path");
        return f;
    }
    public boolean contains(String path){return hashes.containsKey(path);}
    public boolean permitted(int id,long type,long alias,long scope){
        // Canonical OCG/TCG Normal monsters (including Normal Tuners) only.
        // Do not silently resolve aliases or accept hidden/custom-only rows.
        return cardIds.contains(id)&&alias==0&&(scope==1L||scope==2L||scope==3L)&&(type==0x11L||type==0x1011L);
    }
    public File verify(String path)throws IOException{
        String expected=hashes.get(path);
        if(expected==null)throw new IOException("Unlisted pack path: "+path);
        File f=file(path);MessageDigest md=digest();
        if(!f.isFile()||f.length()>512L*1024*1024)throw new IOException("Missing or oversized pack file");
        try(InputStream in=new FileInputStream(f)){byte[] b=new byte[32768];int n;while((n=in.read(b))!=-1)md.update(b,0,n);}
        if(!hex(md.digest()).equals(expected))throw new IOException("Pack hash mismatch: "+path);
        return f;
    }
    public byte[] script(String filename)throws IOException{
        if(filename==null||!filename.matches("[A-Za-z0-9_+.-]+[.]lua"))throw new IOException("Unlisted script name");
        String path="script/"+filename, expected=hashes.get(path);
        if(expected==null)return null;
        byte[] result=bounded(file(path),8L*1024*1024);
        if(!hex(digest().digest(result)).equals(expected))throw new IOException("Pack script hash mismatch");
        return result;
    }
}
