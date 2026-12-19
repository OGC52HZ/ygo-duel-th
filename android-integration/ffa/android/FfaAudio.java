// SPDX-License-Identifier: AGPL-3.0-or-later
package io.github.edo9300.edopro.ffa;

import android.media.AudioAttributes;
import android.media.MediaPlayer;
import java.io.*;
import java.util.*;

/** Optional public FFA cue audio, uses only files imported by the user. No speech synthesis. */
final class FfaAudio implements AutoCloseable {
    private final File root;
    private final ArrayDeque<File> queue=new ArrayDeque<>();
    private MediaPlayer player;
    private int serial;
    private float volume=0.2f;
    private boolean enabled=true;
    FfaAudio(File gameRoot){
        root=new File(gameRoot,"sound");
        File conf=new File(gameRoot,"config/system.conf");
        try(BufferedReader r=new BufferedReader(new FileReader(conf))){
            String line;while((line=r.readLine())!=null){
                String[] kv=line.split("=",2);if(kv.length!=2)continue;
                String name=kv[0].trim(),value=kv[1].trim();
                if(name.equals("enable_sound"))enabled=!value.equals("0");
                if(name.equals("sound_volume"))volume=Math.max(0,Math.min(100,Integer.parseInt(value)))/100f;
            }
        }catch(Exception ignored){}
    }
    private File find(File dir,String key){
        if(key==null||!key.matches("[a-z0-9_]+"))return null;
        for(String ext:new String[]{".wav",".ogg",".mp3",".flac",".opus"}){
            File f=new File(dir,key+ext);if(f.isFile()&&f.length()>0&&f.length()<64L*1024*1024)return f;
        }return null;
    }
    private File resolve(int key,int actor,int viewer){
        String name=FfaCueCatalog.name(key,actor,viewer);
        File voices=new File(root,"voice");File clip=null;
        if(actor>=0&&FfaCueCatalog.sided(key))clip=find(new File(voices,actor==viewer?"self":"opponent"),name);
        if(clip==null)clip=find(voices,name);
        if(clip==null)clip=find(root,FfaCueCatalog.stock(key));
        return clip;
    }
    /** consume once per event; reconnect joins at tail rather than replaying historic announcements. */
    void consume(int[] event,int viewer,boolean catchup){
        for(int i=0;i+2<event.length;i+=3){
            if(event[i]<=serial)continue;
            serial=event[i];if(catchup||!enabled||volume<=0)continue;
            File clip=resolve(event[i+1],event[i+2],viewer);
            if(clip!=null){
                if(queue.size()>=6)queue.removeFirst();queue.addLast(clip);
            }
        }
        next();
    }
    private void next(){
        if(player!=null||queue.isEmpty())return;
        File f=queue.removeFirst();
        MediaPlayer m=new MediaPlayer();player=m;
        try{
            m.setAudioAttributes(new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_GAME).setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build());
            m.setDataSource(f.getPath());m.setVolume(volume,volume);
            m.setOnPreparedListener(p->{if(player==p)p.start();});
            m.setOnCompletionListener(this::finish);
            m.setOnErrorListener((p,w,e)->{finish(p);return true;});
            m.prepareAsync();
        }catch(Exception e){finish(m);}
    }
    private void finish(MediaPlayer m){
        if(player!=m)return;player=null;try{m.release();}catch(Exception ignored){}next();
    }
    void reset(){queue.clear();serial=0;MediaPlayer p=player;player=null;if(p!=null)try{p.release();}catch(Exception ignored){}}
    @Override public void close(){reset();}
}
