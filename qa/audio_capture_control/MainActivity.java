// SPDX-License-Identifier: AGPL-3.0-or-later
package io.github.ogc52hz.audiocaptureqa;
import android.app.Activity;
import android.os.Bundle;
import android.media.AudioAttributes;
import android.media.AudioFormat;
import android.media.AudioManager;
import android.media.AudioTrack;
import android.util.Log;
import android.widget.TextView;

/** Independent Android framework calibration, not game playback and not music. */
public final class MainActivity extends Activity {
    private static final String TAG="GTO_AUDIO_CONTROL";
    @Override public void onCreate(Bundle b) {
        super.onCreate(b);
        TextView v=new TextView(this);v.setText("Synthetic audio QA");setContentView(v);
        new Thread(new Runnable(){ @Override public void run(){playControl();} }).start();
    }
    private void playControl(){
        AudioTrack track=null;
        try {
            final int rate=48000, frames=rate*2, freq=4871;
            short[] pcm=new short[frames*2];
            for (int i=0;i<frames;i++) {
                double fade=Math.min(1.0, Math.min(i, frames-1-i)/(rate*.012));
                pcm[i*2]=pcm[i*2+1]=(short)Math.round(9000*fade*Math.sin(2*Math.PI*freq*i/rate));
            }
            AudioManager mgr=(AudioManager)getSystemService(AUDIO_SERVICE);
            Log.i(TAG,"media_volume="+mgr.getStreamVolume(AudioManager.STREAM_MUSIC)+"/"+mgr.getStreamMaxVolume(AudioManager.STREAM_MUSIC));
            int min=AudioTrack.getMinBufferSize(rate,AudioFormat.CHANNEL_OUT_STEREO,AudioFormat.ENCODING_PCM_16BIT);
            if(min<=0)throw new IllegalStateException("invalid min buffer="+min);
            Log.i(TAG,"minimum_buffer="+min+" bytes");
            track=new AudioTrack.Builder()
                .setAudioAttributes(new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA).setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build())
                .setAudioFormat(new AudioFormat.Builder().setEncoding(AudioFormat.ENCODING_PCM_16BIT).setSampleRate(rate).setChannelMask(AudioFormat.CHANNEL_OUT_STEREO).build())
                .setTransferMode(AudioTrack.MODE_STREAM).setBufferSizeInBytes(Math.max(min,rate*4/4)).build();
            if(track.getState()!=AudioTrack.STATE_INITIALIZED)throw new IllegalStateException("track not initialized");
            track.setVolume(1.0f);track.play();
            int sent=0;
            while(sent<pcm.length){
                int n=track.write(pcm,sent,pcm.length-sent,AudioTrack.WRITE_BLOCKING);
                if(n<=0)throw new IllegalStateException("PCM write failed="+n);
                sent+=n;
            }
            Log.i(TAG,"sent_pcm_samples="+sent);
            long end=android.os.SystemClock.elapsedRealtime()+6000;
            int pos=0;
            while(android.os.SystemClock.elapsedRealtime()<end && pos<frames) {
                Thread.sleep(50);pos=track.getPlaybackHeadPosition();
            }
            if(pos<frames)throw new IllegalStateException("short playback head="+pos);
            Log.i(TAG,"PASS framework playback head="+pos+" expected="+frames+" frequency="+freq);
        } catch (Throwable e){Log.e(TAG,"FAIL framework playback",e);}
        finally {if(track!=null){try{track.stop();}catch(Exception e){}track.release();}}
    }
}
