package dev.audioqueue.control;

import java.util.*;

/** Match the recorded arm and use the nominal three-burst track. No fitting. */
public final class TraceCheck {
    static final class PausingQueue extends QueueReplay.Queue {
        int empty,pauses;
        double stoppedAt,waitMs;
        boolean measured;
        PausingQueue(String policy,int phase){super(policy,10,12,phase);}
        @Override void pull(boolean measure){
            empty=queued>0?0:empty+1;
            super.pull(measure || measured);
            if(empty==12){
                playing=false;
                stoppedAt=next;
                pauses++;
                empty=0;
            }
        }
        @Override void accept(QueueReplay.Packet p){
            measured=p.index>=200;
            super.accept(p);
            if(playing && stoppedAt>0){
                waitMs+=p.ready-stoppedAt;
                stoppedAt=0;
            }
        }
    }

    static void replay(String name,String path,boolean wifi)throws Exception{
        for(var entry:QueueReplay.readTraces(path,wifi).entrySet()){
            int id=entry.getKey();
            boolean reserve=wifi?id==1:id==2 || id==3;
            String policy=reserve?"reserve":"control";
            for(int phase=0;phase<4;phase++){
                var q=new QueueReplay.Queue(policy,10,12,phase);
                var paused=new PausingQueue(policy,phase);
                double shortage=0,trim=0,shortage2=0,trim2=0,wait=0;
                int pauses=0;
                for(var packet:entry.getValue()){
                    q.accept(packet);
                    paused.accept(packet);
                    if(paused.pauses==0 && (paused.starved!=q.starved || paused.mean!=q.mean))
                        throw new AssertionError("Divergence before pause");
                    if(packet.index<200)continue;
                    if(packet.index%100==99){
                        int n=q.fills.size();
                        var window=new ArrayList<>(q.fills.subList(n-100,n));
                        Collections.sort(window);
                        var second=new ArrayList<>(paused.fills.subList(n-100,n));
                        Collections.sort(second);
                        System.out.printf(Locale.ROOT,"%s,%d,%s,%d,%d,%.8f,%.8f,%.8f,%.8f,%.8f,%.8f,%d,%.8f%n",
                            name,id,policy,phase,packet.index/100,
                            q.starved-shortage,q.dropped-trim,(window.get(49)+window.get(50))/2,
                            paused.starved-shortage2,paused.dropped-trim2,(second.get(49)+second.get(50))/2,
                            paused.pauses-pauses,paused.waitMs-wait);
                        shortage2=paused.starved;
                        trim2=paused.dropped;
                        wait=paused.waitMs;
                        pauses=paused.pauses;
                        shortage=q.starved;
                        trim=q.dropped;
                    }
                }
                if(Math.abs(q.output+q.queued+q.discarded-q.input)>.0001)
                    throw new AssertionError("PCM balance");
            }
        }
    }

    public static void main(String[] args)throws Exception{
        var test=new PausingQueue("control",0);
        test.playing=true;
        test.next=1;
        test.advance(41,true);
        if(!test.playing || test.starved!=44)throw new AssertionError("Premature pause");
        test.input=test.queued=4;
        test.advance(89,true);
        if(!test.playing || test.starved!=88)throw new AssertionError("Empty count did not reset");
        test.advance(180,true);
        if(test.playing || test.pauses!=1 || test.starved!=92 || test.stoppedAt!=93)
            throw new AssertionError("Pause threshold or counter accounting");
        test.accept(new QueueReplay.Packet(0,200,201));
        if(!test.playing || test.waitMs!=108)throw new AssertionError("Restart wait");
        System.out.println("trace,id,policy,phase,second,missing,trimmed,fill,restart_missing,restart_trimmed,restart_fill,pauses,wait");
        replay("initial","data/wifi.csv",true);
        replay("paced","data/paced/wifi.csv",true);
        replay("acoustic","data/acoustic/wifi.csv",true);
        replay("stress","data/reserve.csv",false);
    }
}
