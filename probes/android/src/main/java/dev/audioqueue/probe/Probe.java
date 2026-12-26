package dev.audioqueue.probe;

import android.app.Activity;
import android.media.*;
import android.os.Bundle;
import android.os.Process;
import android.widget.*;
import java.io.*;
import java.util.Arrays;

public final class Probe extends Activity {
    private static final int RATE=48000, BURST=192;
    private static final String FILE="control.csv";
    private volatile boolean stopped;
    private boolean speaker;
    private TextView status;
    private Button start;

    @Override public void onCreate(Bundle b) {
        super.onCreate(b);
        speaker=getIntent().getBooleanExtra("speaker",false);
        LinearLayout box=new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(48,140,48,48);
        status=new TextView(this);
        status.setTextSize(18);
        status.setText("AudioTrack control\n\nSix trials play a quiet tone for about 102 seconds. Lower the volume before starting. Leaving this screen stops the run.");
        box.addView(status);
        start=new Button(this);
        start.setText("Run playback test");
        box.addView(start);
        setContentView(box);
        start.setOnClickListener(v -> begin());
        if (getIntent().getBooleanExtra("run",false) && b==null) begin();
    }

    private void begin() {
        stopped=false;
        start.setEnabled(false);
        status.setKeepScreenOn(true);
        deleteFile(FILE);
        new Thread(() -> {
            StringBuilder rows=new StringBuilder("trial,requested_frames,active_frames,capacity_frames,perf_mode,route_type,writes,elapsed_ms,underruns,write_p95_us,write_max_us,median_pending_frames\n");
            String outcome;
            try {
                Process.setThreadPriority(Process.THREAD_PRIORITY_URGENT_AUDIO);
                int[] order={2,3,4,4,3,2};
                for(int i=0;i<order.length;i++){
                    int trial=i+1, frames=order[i]*BURST;
                    runOnUiThread(() -> status.setText("Trial "+trial+" / 6\nRequested buffer "+frames+" frames\n\nLeave this screen to stop."));
                    if(stopped) throw new InterruptedException();
                    rows.append(measure(trial,frames));
                }
                try(FileOutputStream file=openFileOutput(FILE,MODE_PRIVATE)){
                    file.write(rows.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8));
                }
                outcome="Complete · control.csv saved in app storage";
            } catch(InterruptedException ex) {
                outcome="Interrupted · no results saved";
            } catch(Exception ex) {
                outcome="Test failed · "+ex.getMessage();
            }
            String message=outcome;
            runOnUiThread(()->{
                status.setKeepScreenOn(false);
                status.setText(message);
                start.setEnabled(true);
            });
        },"QueueProbe").start();
    }

    @Override protected void onPause(){
        stopped=true;
        super.onPause();
    }

    private String measure(int trial,int requested) throws InterruptedException {
        short[] pcm=new short[2*BURST];
        // Two complete cycles per write (500 Hz). No allocation in the write loop.
        for(int i=0;i<BURST;i++) pcm[2*i]=pcm[2*i+1]=(short)(160*Math.sin(4*Math.PI*i/BURST));
        int[] times=new int[10000], pending=new int[10000];
        int min=AudioTrack.getMinBufferSize(RATE,AudioFormat.CHANNEL_OUT_STEREO,AudioFormat.ENCODING_PCM_16BIT);
        AudioTrack track=new AudioTrack.Builder()
            .setAudioAttributes(new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA)
                .setContentType(AudioAttributes.CONTENT_TYPE_MUSIC).build())
            .setAudioFormat(new AudioFormat.Builder().setSampleRate(RATE)
                .setChannelMask(AudioFormat.CHANNEL_OUT_STEREO).setEncoding(AudioFormat.ENCODING_PCM_16BIT).build())
            .setPerformanceMode(AudioTrack.PERFORMANCE_MODE_LOW_LATENCY)
            .setTransferMode(AudioTrack.MODE_STREAM)
            .setBufferSizeInBytes(Math.max(min,6*BURST*4)).build();
        try {
            if(speaker){
                AudioManager manager=getSystemService(AudioManager.class);
                boolean selected=false;
                for(AudioDeviceInfo d:manager.getDevices(AudioManager.GET_DEVICES_OUTPUTS)){
                    if(d.getType()==AudioDeviceInfo.TYPE_BUILTIN_SPEAKER){
                        selected=track.setPreferredDevice(d);
                        break;
                    }
                }
                if(!selected) throw new IllegalStateException("Speaker unavailable");
            }
            int active=track.setBufferSizeInFrames(requested);
            if(active<=0) throw new IllegalStateException("Buffer rejected");
            track.play();
            long warm=System.nanoTime()+2_000_000_000L;
            int sent=0;
            while(System.nanoTime()<warm){write(track,pcm);sent+=BURST;}
            AudioDeviceInfo route=track.getRoutedDevice();
            if(route==null) throw new IllegalStateException("No route");
            if(speaker && route.getType()!=AudioDeviceInfo.TYPE_BUILTIN_SPEAKER)
                throw new IllegalStateException("Speaker request was not honored");
            int initial=track.getUnderrunCount(), n=0;
            long startNs=System.nanoTime(), now=startNs;
            while(now-startNs<15_000_000_000L){
                long before=System.nanoTime();
                write(track,pcm);
                now=System.nanoTime();
                sent+=BURST;
                times[n]=(int)((now-before)/1000);
                pending[n++]=sent-track.getPlaybackHeadPosition();
            }
            int events=track.getUnderrunCount()-initial;
            if(track.getRoutedDevice()==null || route.getId()!=track.getRoutedDevice().getId())
                throw new IllegalStateException("Route changed");
            Arrays.sort(times,0,n);
            Arrays.sort(pending,0,n);
            return trial+","+requested+","+active+","+track.getBufferCapacityInFrames()+","+track.getPerformanceMode()
                +","+route.getType()+","+n+","+(now-startNs)/1000000+","+events+","+times[(int)Math.ceil(.95*n)-1]
                +","+times[n-1]+","+pending[n/2]+"\n";
        } finally {track.release();}
    }

    private void write(AudioTrack track,short[] pcm) throws InterruptedException {
        if(stopped) throw new InterruptedException();
        if(track.write(pcm,0,pcm.length,AudioTrack.WRITE_BLOCKING)!=pcm.length)
            throw new IllegalStateException("Short PCM write");
    }
}
