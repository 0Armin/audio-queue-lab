package dev.audioqueue.control;

import java.io.*;
import java.util.*;

/** Deterministic event replay of a PCM queue. Time in ms. No Android dependency. */
public final class QueueReplay {
    static final class Packet {
        final double enter,ready;
        final int index;
        Packet(int index,double enter,double ready){this.index=index;this.enter=enter;this.ready=ready;}
    }
    static class Queue {
        final BurstReserve reserve=new BurstReserve();
        final String policy;
        final double duration, track, phase;
        final List<Double> fills=new ArrayList<>();
        double queued,starved,dropped,next,prior,mean,step=1,jitter=1;
        double input,output,discarded;
        int reads;
        boolean playing;
        Queue(String policy,int duration,int track,int phase){
            this.policy=policy;this.duration=duration;this.track=track;this.phase=phase;
        }
        void pull(boolean measure){
            double want=step*4, taken=Math.min(queued,want);
            queued-=taken;
            output+=taken;
            if(measure){
                starved+=4*(1-taken/want);
                reads++;
            }
        }
        double hardware(){return playing?track:0;}
        double trimMargin(){return Math.max(16,duration);}
        double startFloor(Packet p,double floor){return floor;}
        void onStart(Packet p){}
        void advance(double until,boolean measure){
            while(playing && next<=until){
                pull(measure);
                next+=4;
            }
        }
        void accept(Packet p){
            boolean measure=p.index*duration>=2000;
            advance(p.ready,measure);
            if(p.index>0)
                jitter+=(Math.abs(p.enter-prior-duration)-jitter)*.0625;
            prior=p.enter;
            double base=Math.min(14,4+2*jitter);
            double floor=reserve.update(Math.round(p.ready*1e6),p.index*(long)(48*duration),(float)base,4);
            if(policy.equals("control")) floor=base;
            double target=Math.max(7.5,Math.min(19+floor-base,floor+duration/2));
            double hw=hardware();
            double goal=floor+duration-hw;
            double max=Math.max(duration+8,goal+trimMargin());
            if(queued+duration>max && queued>5){
                double trim=Math.max(0,Math.min(queued-5,queued+duration-Math.max(5,goal)));
                queued-=trim;
                discarded+=trim;
                if(measure) dropped+=trim;
            }
            queued+=duration;
            input+=duration;
            double mid=queued+hw-duration/2;
            mean=p.index<4?mid:mean*.94+mid*.06;
            if(measure) fills.add(mean);
            double err=mean-target;
            step=Math.abs(err)<=1.8?1:1+Math.max(-.002,Math.min(.002,err*.00025));
            if(!playing && queued>=startFloor(p,floor)){
                playing=true;
                onStart(p);
                // Blocking writer fills active track and prepares one pending burst.
                for(int k=0;k<=track;k+=4)pull(false);
                next=p.ready+phase+1;
            }
            if(Math.abs(input-output-discarded-queued)>.0001 || queued<0)
                throw new AssertionError("PCM balance");
        }
        void report(String trace,int trial) {
            Collections.sort(fills);
            int n=fills.size();
            if(n==0||reads==0) throw new IllegalStateException();
            System.out.printf(Locale.ROOT,"%s,%d,%s,%.0f,%.0f,%.0f,%d,%.5f,%.5f,%.5f,%.5f%n",
                trace,trial,policy,duration,track,phase,reads,starved,dropped,
                (fills.get((n-1)/2)+fills.get(n/2))/2,fills.get((int)Math.ceil(.95*n)-1));
        }
    }

    static void run(String name,int trial,int duration,List<Packet> packets){
        for(int track:new int[]{8,12,16})for(int phase=0;phase<4;phase++){
            for(String policy:new String[]{"control","reserve"}){
                Queue q=new Queue(policy,duration,track,phase);
                for(Packet p:packets) q.accept(p);
                q.report(name,trial);
            }
        }
    }
    static Map<Integer,List<Packet>> readTraces(String path,boolean wifi)throws IOException{
        Map<Integer,List<Packet>> traces=new TreeMap<>();
        try(BufferedReader in=new BufferedReader(new FileReader(path))){
            String header=in.readLine();
            if(!header.startsWith(wifi?"packet,reserve,":"trial,reserve,"))throw new IOException(header);
            String line;
            while((line=in.readLine())!=null){
                String[] x=line.split(",");
                int id=Integer.parseInt(wifi?x[1]:x[0]);
                List<Packet> list=traces.computeIfAbsent(id,k->new ArrayList<>());
                int i=Integer.parseInt(x[wifi?0:2]);
                double enter=Double.parseDouble(x[wifi?3:4])/1000;
                double ready=Double.parseDouble(x[wifi?4:5])/1000;
                if(i!=list.size()||ready<enter||(i>0&&enter<list.get(i-1).ready))throw new IOException(line);
                list.add(new Packet(i,enter,ready));
            }
        }
        if(traces.size()!=(wifi?2:4))throw new IOException(path);
        for(Map.Entry<Integer,List<Packet>> e:traces.entrySet()){
            if(e.getValue().size()!=(wifi?4400:3200))throw new IOException("Incomplete trace");
        }
        return traces;
    }
    static void measured(String name,String path,boolean wifi)throws IOException{
        readTraces(path,wifi).forEach((id,packets)->run(name,id,10,packets));
    }
    static List<Packet> schedule(int seed,int d,String type){
        Random rng=new Random(seed);
        List<Packet> packets=new ArrayList<>();
        double blocked=0,ready=0;
        for(int i=0;i<32000/d;i++){
            double t=i*d;
            // Delays preserve order. There is no packet loss in this model.
            if(type.equals("mixed") && t>=6000 && t<22000 && rng.nextDouble()<d/650.)
                blocked=t+8+rng.nextInt(33);
            if(type.equals("single") && t==10000)blocked=t+36;
            double enter=Math.max(ready,Math.max(blocked,t+Math.abs(rng.nextGaussian())*1.1));
            ready=enter+d*(.05+.06*rng.nextDouble());
            packets.add(new Packet(i,enter,ready));
        }
        return packets;
    }
    public static void main(String[] args)throws Exception{
        System.out.println("trace,trial,policy,packet_ms,track_ms,phase,reads,missing_ms,trimmed_ms,median_ms,p95_ms");
        if(args.length==0){
            measured("initial","data/wifi.csv",true);
            measured("paced","data/paced/wifi.csv",true);
            measured("acoustic","data/acoustic/wifi.csv",true);
            measured("stress","data/reserve.csv",false);
        }else if(args[0].equals("validation")){
            for(int seed=731;seed<743;seed++)for(int d:new int[]{10,20})
                for(String type:new String[]{"stable","single","mixed"})run(type,seed,d,schedule(seed,d,type));
        }else throw new IllegalArgumentException();
    }
}
