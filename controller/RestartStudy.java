package dev.audioqueue.control;

import java.util.*;

/** Place only source-backed portions of bursts on a simulated output clock. */
public final class RestartStudy extends QueueReplay.Queue {
    static final class Timeline {
        double end=Double.NEGATIVE_INFINITY, run, first=Double.NaN, stable=Double.NaN;
        double anchor=Double.NaN, coverage, longest, tailCoverage, sustained=Double.NaN;
        int breaks;

        void add(double start,double length){
            if(length<=0)return;
            if(start<end-1e-7)throw new AssertionError("Overlapping source audio");
            if(Double.isNaN(anchor)){
                end=start+length;
                return;
            }
            if(start-anchor>=2000)return;
            if(start<anchor)throw new AssertionError("Pending source audio after flush");
            double gap=start-Math.max(anchor,end);
            if(gap>1e-7){
                if(end>=anchor && gap>=4 && end<anchor+1000)breaks++;
                run=start;
                longest=Math.max(longest,Math.min(start,anchor+1000)-Math.max(anchor,end));
            }
            if(Double.isNaN(first))first=run=start;
            end=start+length;
            coverage+=Math.max(0,Math.min(end,anchor+1000)-start);
            tailCoverage+=Math.max(0,Math.min(end,anchor+2000)-Math.max(start,anchor+1000));
            if(Double.isNaN(stable) && end-run>=60-1e-7)stable=run;
            if(Double.isNaN(sustained) && end-run>=120-1e-7)sustained=run;
        }
    }

    final Timeline line=new Timeline();
    final String rule;
    double slot, previousReady=Double.NEGATIVE_INFINITY, trimAtReturn;
    int empty, pauses;

    RestartStudy(int duration,int track,int phase,String rule){
        super("reserve",duration,track,phase);
        this.rule=rule;
    }

    @Override double startFloor(QueueReplay.Packet p,double floor){
        if(pauses==0)return floor;
        if(Double.isNaN(line.anchor)){
            line.anchor=p.ready;
            trimAtReturn=discarded;
            if(line.end>p.ready)throw new AssertionError("Flush lost PCM");
        }
        return switch(rule){
            case "current" -> floor;
            case "one" -> Math.min(floor,duration);
            case "two" -> Math.min(floor,2*duration);
            case "burst" -> p.ready-previousReady<=6 ? Math.min(floor,2*duration):floor;
            case "cadence" -> duration==20 && p.ready-previousReady>=16 && p.ready-previousReady<=24
                ? Math.min(floor,40):floor;
            default -> throw new IllegalArgumentException();
        };
    }

    @Override void onStart(QueueReplay.Packet p){
        slot=p.ready+phase+1;
    }
    @Override void accept(QueueReplay.Packet p){
        super.accept(p);
        previousReady=p.ready;
    }
    @Override void pull(boolean measure){
        double valid=Math.min(4,queued/step);
        line.add(slot,valid);
        slot+=4;
        super.pull(measure);
        empty=valid==0?empty+1:0;
        if(empty==12){
            if(line.end>next)throw new AssertionError("Nonempty flush");
            playing=false;
            empty=0;
            pauses++;
        }
    }

    static List<QueueReplay.Packet> schedule(int seed,int d,String shape){
        Random rng=new Random(seed*100003L);
        List<QueueReplay.Packet> packets=new ArrayList<>();
        double ready=0;
        int hold=86+rng.nextInt(13), follow=48+rng.nextInt(33);
        for(int t=0;t<6800;t+=d){
            double arrival=t+Math.abs(rng.nextGaussian())*1.1;
            if(t>=4000){
                int prefix=switch(shape){
                    case "batch" -> 0;
                    case "solo" -> 1;
                    case "pair" -> 2;
                    case "paced","third","jitter" -> 1000;
                    default -> throw new IllegalArgumentException();
                };
                double delayed=4000+hold;
                if(t>=4000+prefix*d && prefix>0)delayed+=follow;
                if(prefix==1000){
                    delayed=arrival+hold;
                    if(shape.equals("third") && t>=4000+2*d)
                        delayed=Math.max(delayed,4000+hold+2*d+follow);
                    if(shape.equals("jitter"))delayed+=rng.nextDouble()*12;
                }
                arrival=Math.max(arrival,delayed);
            }
            double enter=Math.max(ready,arrival);
            ready=enter+d*(.05+.06*rng.nextDouble());
            packets.add(new QueueReplay.Packet(t/d,enter,ready));
        }
        return packets;
    }

    static void run(List<QueueReplay.Packet> packets,String shape,int seed,int d,int track,boolean validation){
        for(int phase=0;phase<4;phase++){
            double anchor=Double.NaN;
            for(String rule:validation?List.of("current","cadence"):List.of("current","one","two","burst")){
                var q=new RestartStudy(d,track,phase,rule);
                for(var p:packets)q.accept(p);
                Timeline l=q.line;
                if(Double.isNaN(anchor))anchor=l.anchor;
                if(l.anchor!=anchor || Double.isNaN(l.sustained) || l.sustained>anchor+1880
                   || q.prior<anchor+2050 || l.coverage>1000.00001 || l.tailCoverage>1000.00001)
                    throw new AssertionError("Incomplete window "+shape+" "+seed+" "+d+" "+phase);
                System.out.printf(Locale.ROOT,"%s,%s,%d,%d,%d,%d,%s,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%d,%d,%.6f%n",
                    validation?"validation":"exploration",shape,seed,d,track,phase,rule,l.first-anchor,l.stable-anchor,l.sustained-anchor,1000-l.coverage,
                    1000-l.tailCoverage,l.longest,l.breaks,q.pauses-1,q.discarded-q.trimAtReturn);
            }
        }
    }

    public static void main(String[] args)throws Exception{
        Timeline test=new Timeline();
        test.anchor=0;
        test.add(2,10);
        test.add(62,60);
        test.add(122,1000);
        if(test.breaks!=1 || test.stable!=62 || test.coverage!=948 || test.tailCoverage!=122 || test.longest!=50)
            throw new AssertionError("Coverage arithmetic");
        System.out.println("stage,shape,seed,packet_ms,track_ms,phase,rule,first,stable,sustained,uncovered,tail,longest,breaks,repauses,trim");
        run(QueueReplay.readTraces("data/paced/wifi.csv",true).get(1),"recorded",0,10,12,false);
        for(int seed=2101;seed<=2124;seed++)for(int d:new int[]{10,20})
            for(String shape:List.of("batch","solo","pair","paced"))run(schedule(seed,d,shape),shape,seed,d,12,false);
        for(int seed=3101;seed<=3124;seed++)for(int track:new int[]{8,12,16})
            for(String shape:List.of("batch","solo","pair","paced","third","jitter"))
                run(schedule(seed,20,shape),shape,seed,20,track,true);
    }
}
