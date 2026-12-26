package dev.audioqueue.control;

import java.util.*;

/** Hardware drains independently of the blocking writer. All times in ms. */
public class WriterReplay extends QueueReplay.Queue {
    int active, available, gap, events;
    final int stall;
    final boolean grow;
    double wake=Double.POSITIVE_INFINITY;
    boolean dry;
    final double[] offsets=new double[10];

    WriterReplay(int start, int phase, int stall, boolean grow) {
        super("reserve",20,start,phase);
        active=available=start;
        this.stall=stall;
        this.grow=grow;
    }

    @Override double hardware(){return playing?available:0;}

    void refill(boolean measure,double now){
        if(dry && grow)active=Math.min(16,active+4);
        dry=false;
        while(available<active){
            // Submit the pending burst, then prepare its replacement.
            available+=4;
            pull(measure);
        }
        wake=Double.POSITIVE_INFINITY;
    }

    @Override void advance(double until,boolean measure){
        while(playing && Math.min(next,wake)<=until){
            if(wake<next){
                refill(measure,wake);
                continue;
            }
            if(available>0)available-=4;
            else{
                if(measure){
                    gap+=4;
                    if(!dry)events++;
                }
                dry=true;
            }
            // Hardware consumes first on coincident deadlines.
            int slot=(int)Math.floor((next-4000)/2500);
            double start=slot<0 || slot>=10?Double.POSITIVE_INFINITY:4000+2500*slot+offsets[slot];
            if(next>=start && next<start+stall)wake=start+stall;
            else refill(measure,next);
            next+=4;
        }
        if(available<0 || available>active || active>16)throw new AssertionError();
    }

    static void checks(){
        for(int size:new int[]{8,12,16}){
            for(int delay:new int[]{0,6,10,14,18,22}){
                WriterReplay q=new WriterReplay(size,0,delay,false);
                q.playing=true;
                q.next=4001;
                q.queued=100;
                q.advance(4030,true);
                int expected=Math.max(0,4*((delay+2)/4)-size);
                if(q.gap!=expected || q.available!=size || q.reads*4+q.gap!=32)
                    throw new AssertionError("Single hold accounting");
            }
        }
        WriterReplay q=new WriterReplay(8,0,22,true);
        q.playing=true;
        q.next=4001;
        q.advance(4030,true);
        if(q.events!=1 || q.active!=12)throw new AssertionError("One increase per outage");
        q.advance(9050,true);
        if(q.events!=3 || q.active!=16)throw new AssertionError("Maximum size");
    }

    public static void main(String[] args){
        checks();
        System.out.println("timing,network,seed,stall_ms,phase,policy,final_ms,events,hardware_gap_ms,missing_pcm_ms,trimmed_ms,median_fill_ms");
        for(String timing:new String[]{"locked","random"})
        for(String network:new String[]{"stable","mixed"})for(int seed=941;seed<=952;seed++){
            List<QueueReplay.Packet> packets=QueueReplay.schedule(seed,20,network);
            for(int phase=0;phase<4;phase++){
                QueueReplay.Queue baseline=new QueueReplay.Queue("reserve",20,8,phase);
                for(QueueReplay.Packet p:packets)baseline.accept(p);
                for(int delay:new int[]{0,6,10,14,18,22})for(int size:new int[]{8,12,16,-8,-12}){
                    WriterReplay q=new WriterReplay(Math.abs(size),phase,delay,size<0);
                    if(timing.equals("random")){
                        Random rng=new Random(1000003L*seed);
                        for(int i=0;i<10;i++)q.offsets[i]=rng.nextDouble()*1800;
                    }
                    for(QueueReplay.Packet p:packets)q.accept(p);
                    if(delay==0 && size==8 && (!q.fills.equals(baseline.fills)
                            || q.starved!=baseline.starved || q.dropped!=baseline.dropped))
                        throw new AssertionError("No-stall regression");
                    if(4*q.reads+q.gap!=4*baseline.reads+q.active-Math.abs(size))
                        throw new AssertionError("Output balance");
                    Collections.sort(q.fills);
                    int n=q.fills.size();
                    System.out.printf(Locale.ROOT,"%s,%s,%d,%d,%d,%s%d,%d,%d,%d,%.5f,%.5f,%.5f%n",
                        timing,network,seed,delay,phase,size<0?"grow":"fixed",Math.abs(size),
                        q.active,q.events,q.gap,q.starved,q.dropped,(q.fills.get(n/2-1)+q.fills.get(n/2))/2);
                }
            }
        }
    }
}
