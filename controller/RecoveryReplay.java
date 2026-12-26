package dev.audioqueue.control;

import java.util.*;

/** Factorial comparison of startup counter handling and output capacity recovery. */
public final class RecoveryReplay extends WriterReplay {
    final String recovery;
    boolean pending;
    boolean missedRefill;
    int shrinks;
    double lastRisk;

    RecoveryReplay(int phase, int hold, boolean pending, String recovery, double[] schedule) {
        super(8,phase,hold,true);
        this.pending=pending;
        this.recovery=recovery;
        System.arraycopy(schedule,0,offsets,0,10);
    }

    @Override void refill(boolean measure,double now){
        // A cumulative warmup count is first checked after roughly 12 writes.
        if(pending && now>=50){
            pending=false;
            active+=4;
            lastRisk=now;
        }
        if(dry || (recovery.equals("guard") && available==0))lastRisk=now;
        if(available<active-4 && now>60)missedRefill=true;
        boolean eligible=recovery.equals("startup") ? !missedRefill && shrinks==0 && now-lastRisk>=16000
            : !recovery.equals("keep") && now-lastRisk>=8000;
        if(eligible && active>8){
            // After consumption, skip one refill. Never discard queued samples.
            if(available>active-4)throw new AssertionError("Would discard audio");
            active-=4;
            shrinks++;
            lastRisk=now;
        }
        super.refill(measure,now);
    }

    static double[] holds(int seed,String shape){
        Random r=new Random(700001L*seed);
        double[] h=new double[10];
        for(int i=0;i<10;i++){
            boolean on=switch(shape){
                case "none" -> false;
                case "once" -> i==0;
                case "return" -> i==0 || i==5;
                case "late" -> i==8;
                case "lateReturn" -> i==0 || i==8;
                case "often","decode" -> true;
                default -> throw new IllegalArgumentException();
            };
            h[i]=on?r.nextDouble()*1800:Double.POSITIVE_INFINITY;
        }
        return h;
    }

    // Pause decoder work only. Packets remain ordered and retain their service cost.
    static List<QueueReplay.Packet> decoder(List<QueueReplay.Packet> input,double[] offsets,int duration){
        List<QueueReplay.Packet> result=new ArrayList<>();
        double ready=0;
        for(QueueReplay.Packet p:input){
            double enter=Math.max(ready,p.enter);
            double end=enter+p.ready-p.enter;
            for(int i=0;i<10;i++){
                double start=4000+2500*i+offsets[i];
                if(enter>=start && enter<start+duration){
                    enter=start+duration;
                    end=enter+(p.ready-p.enter);
                }else if(enter<start && end>start)end+=duration;
            }
            ready=end;
            result.add(new QueueReplay.Packet(p.index,enter,ready));
        }
        return result;
    }

    public static void main(String[] args){
        WriterReplay.checks();
        boolean validate=args.length==1 && args[0].equals("validate");
        int first=validate?1701:1201;
        var shapes=validate?List.of("none","once","return","often","decode","late","lateReturn")
                           :List.of("none","once","return","often","decode");
        var policies=validate?List.of("keep","timer","startup"):List.of("keep","timer","guard");
        System.out.println("network,shape,hold,seed,phase,startup,recovery,final_ms,shrinks,gap_ms,missing_ms,trim_ms,fill_ms,last4_ms");
        for(String network:List.of("stable","mixed"))for(int seed=first;seed<first+12;seed++){
            var base=QueueReplay.schedule(seed,20,network);
            for(String shape:shapes){
                double[] offsets=holds(seed,shape);
                for(int hold:shape.equals("none")?new int[]{0}:new int[]{10,14}){
                    boolean decode=shape.equals("decode");
                    var packets=decode?decoder(base,offsets,hold):base;
                    for(int phase=0;phase<4;phase++){
                        for(boolean count:new boolean[]{true,false}){
                            if(validate && !count)continue;
                            RecoveryReplay ref=null;
                            for(String policy:policies){
                                RecoveryReplay q=new RecoveryReplay(phase,decode?0:hold,count,policy,offsets);
                                for(var p:packets)q.accept(p);
                                if(ref==null)ref=q;
                                if(policy.equals("startup") && q.shrinks>1)throw new AssertionError("Repeated shrink");
                                if(q.reads*4+q.gap-q.active!=ref.reads*4+ref.gap-ref.active)
                                    throw new AssertionError("Output balance");
                                if(q.active<8 || q.active>16 || q.available!=q.active || q.pending)
                                    throw new AssertionError("Capacity");
                                if(hold==0 && (q.gap!=0 || q.active!=(count && policy.equals("keep")?12:8)))
                                    throw new AssertionError("Startup");
                                if(decode && q.gap!=0)throw new AssertionError("Unexpected writer gap");
                                int n=q.fills.size();
                                double avg=q.fills.stream().mapToDouble(x->x).average().orElseThrow();
                                double tail=q.fills.subList(n-200,n).stream().mapToDouble(x->x).average().orElseThrow();
                                System.out.printf(Locale.ROOT,"%s,%s,%d,%d,%d,%s,%s,%d,%d,%d,%.5f,%.5f,%.5f,%.5f%n",
                                    network,shape,hold,seed,phase,count?"count":"ignore",policy,
                                    q.active,q.shrinks,q.gap,q.starved,q.dropped,avg,tail);
                            }
                        }
                    }
                }
            }
        }
    }
}
