package io.github.edo9300.edopro;
import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.zip.*;
import java.awt.image.BufferedImage;
import javax.imageio.ImageIO;

public class PictureZipImportTest {
    static int checks;
    static void check(boolean ok,String why){checks++;if(!ok)throw new AssertionError(why);}
    static byte[] image(String format)throws IOException{
        BufferedImage b=new BufferedImage(2,3,BufferedImage.TYPE_INT_RGB);
        b.setRGB(0,0,0x112233);ByteArrayOutputStream out=new ByteArrayOutputStream();
        if(!ImageIO.write(b,format,out))throw new IOException("encoder missing");
        return out.toByteArray();
    }
    static byte[] zip(String[] names,byte[][] data)throws IOException {
        ByteArrayOutputStream out=new ByteArrayOutputStream();
        try(ZipOutputStream z=new ZipOutputStream(out)){
            for(int i=0;i<names.length;i++){z.putNextEntry(new ZipEntry(names[i]));z.write(data[i]);z.closeEntry();}
        }return out.toByteArray();
    }
    static byte[] stored(String name,byte[] bytes)throws IOException{
        ByteArrayOutputStream out=new ByteArrayOutputStream();
        try(ZipOutputStream z=new ZipOutputStream(out)){
            CRC32 crc=new CRC32();crc.update(bytes);
            ZipEntry e=new ZipEntry(name);e.setMethod(ZipEntry.STORED);e.setSize(bytes.length);
            e.setCompressedSize(bytes.length);e.setCrc(crc.getValue());
            z.putNextEntry(e);z.write(bytes);z.closeEntry();
        }return out.toByteArray();
    }
    static boolean valid(File f,String ext){
        try{
            byte[] x=Files.readAllBytes(f.toPath());
            boolean header=ext.equals("png")?x.length>=4 && (x[0]&255)==137 && x[1]==80 && x[2]==78 && x[3]==71:
                x.length>=3 && (x[0]&255)==255 && (x[1]&255)==216 && (x[2]&255)==255;
            return header && ImageIO.read(f)!=null;
        }catch(IOException e){return false;}
    }
    static PictureZipImport.Result run(Path game,byte[] b,PictureZipImport.Limits limits)throws IOException{
        return PictureZipImport.run(game.toFile(),new ByteArrayInputStream(b),PictureZipImportTest::valid,()->false,(i,e)->{},limits);
    }
    static long committed(Path game)throws IOException{
        Path d=game.resolve("pics").resolve(PictureZipImport.IMPORT_DIR);
        if(!Files.isDirectory(d))return 0;
        try(var fs=Files.list(d)){return fs.filter(f->Files.isRegularFile(f.resolve(PictureZipImport.COMPLETE))).count();}
    }
    static long stagingCount(Path game)throws IOException{
        Path d=game.resolve("pics").resolve(PictureZipImport.STAGE_DIR);
        if(!Files.isDirectory(d))return 0;
        try(var fs=Files.list(d)){return fs.count();}
    }
    static void fails(Path game,byte[] z,PictureZipImport.Limits lim,long before,String why)throws Exception{
        boolean failed=false;try{run(game,z,lim);}catch(IOException e){failed=true;}
        check(failed,why+" should fail");check(committed(game)==before,why+" committed nothing");check(stagingCount(game)==0,why+" cleaned");
    }
    public static void main(String[] args)throws Exception{
        Path tmp=Files.createTempDirectory("dmgx-pics-test"),game=tmp.resolve("game");Files.createDirectory(game);
        Path pics=game.resolve("pics");Files.createDirectory(pics);
        byte[] png=image("png"),jpg=image("jpg"),original={1,2,3},bad={9,8,7};
        Files.write(pics.resolve("123.jpg"),original);
        PictureZipImport.Limits std=new PictureZipImport.Limits(1000000,1000000,100000,50,20);
        byte[] first=zip(new String[]{"ProjectIgnis/pics/123.jpg","pics/456.PNG","EDOPro/pics/000456.jpg","789.jpg","README.txt","pics/field/111.png","pics/cover/112.png","0.png","4294967296.png"},
              new byte[][]{jpg,png,jpg,bad,bad,png,png,png,png});
        PictureZipImport.Result r=run(game,first,std);
        check(r.committed&&r.imported==1,"one valid imported");
        check(r.existing==1,"existing skipped");
        check(r.duplicate==1,"canonical duplicate skipped");
        check(r.invalid==1,"invalid rejected");
        check(r.ignored==5,"field/cover/nonfaces ignored");
        check(Arrays.equals(Files.readAllBytes(pics.resolve("123.jpg")),original),"original bytes preserved");
        check(!Files.exists(pics.resolve("456.png")),"original directory untouched");
        check(committed(game)==1&&stagingCount(game)==0,"atomic committed directory only");
        try(var ds=Files.list(pics.resolve(PictureZipImport.IMPORT_DIR))){
            Path d=ds.findFirst().orElseThrow();
            check(Arrays.equals(Files.readAllBytes(d.resolve("456.png")),png),"new exact bytes");
        }
        r=run(game,zip(new String[]{"456.jpg","890.JPEG"},new byte[][]{jpg,jpg}),std);
        check(r.imported==1&&r.existing==1&&committed(game)==2,"prior imports not replaced");
        r=run(game,zip(new String[]{"123.png","456.png","890.jpg"},new byte[][]{png,png,jpg}),std);
        check(!r.committed&&r.imported==0&&r.existing==3&&committed(game)==2,"no change duplicate-only import");
        long before=committed(game);
        for(String unsafe:new String[]{"../evil.jpg","pics/../../evil.jpg","/900.jpg","C:/900.jpg","pics\\900.jpg","pics//900.jpg","./900.jpg","pics/./900.jpg"}){
            fails(game,zip(new String[]{"900.jpg",unsafe},new byte[][]{jpg,jpg}),std,before,unsafe);
        }
        check(!Files.exists(tmp.resolve("evil.jpg"))&&!Files.exists(game.resolve("evil.jpg")),"no traversal write");
        fails(game,zip(new String[]{"README.txt"},new byte[][]{new byte[4096]}),new PictureZipImport.Limits(100000,100000,512,10,10),before,"ignored bomb");
        fails(game,zip(new String[]{"a","b"},new byte[][]{new byte[80],new byte[80]}),new PictureZipImport.Limits(100000,100,100,10,10),before,"expanded total");
        fails(game,zip(new String[]{"901.png","902.png"},new byte[][]{png,png}),new PictureZipImport.Limits(100000,100000,100000,1,10),before,"entry count");
        fails(game,zip(new String[]{"901.png","902.png"},new byte[][]{png,png}),new PictureZipImport.Limits(100000,100000,100000,10,1),before,"image count");
        fails(game,zip(new String[]{"901.png"},new byte[][]{png}),new PictureZipImport.Limits(10,100000,100000,10,10),before,"compressed count");
        byte[] crc=stored("901.png",png);crc[30+"901.png".length()+10]^=1;
        fails(game,crc,std,before,"bad CRC");
        fails(game,new byte[]{1,2,3,4},std,before,"not ZIP");
        fails(game,zip(new String[]{},new byte[][]{}),std,before,"empty ZIP");
        int[] calls={0};boolean cancelled=false;
        try{PictureZipImport.run(game.toFile(),new ByteArrayInputStream(zip(new String[]{"901.png","902.png"},new byte[][]{png,png})),
             PictureZipImportTest::valid,()->++calls[0]>2,(i,e)->{},std);}
        catch(PictureZipImport.ImportCancelled e){cancelled=true;}
        check(cancelled&&committed(game)==before&&stagingCount(game)==0,"cancel atomic cleanup");
        Path game2=tmp.resolve("game2"),outside=tmp.resolve("outside");Files.createDirectory(game2);Files.createDirectory(outside);
        Files.createSymbolicLink(game2.resolve("pics"),outside);
        boolean symlink=false;try{run(game2,zip(new String[]{"901.png"},new byte[][]{png}),std);}catch(IOException e){symlink=true;}
        check(symlink,"symlink pics refused");
        try(var fs=Files.list(outside)){check(fs.count()==0,"outside unchanged");}
        System.out.println("PASS "+checks+" local picture ZIP assertions (host Java, not device)");
        try(var paths=Files.walk(tmp)){for(Path x:paths.sorted(Comparator.reverseOrder()).toList())Files.deleteIfExists(x);}
    }
}
