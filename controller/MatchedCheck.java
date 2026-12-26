package dev.audioqueue.control;

import java.io.*;
import java.util.*;

/** Evaluate the existing queue model without fitting to these replay outcomes. */
public final class MatchedCheck {
    public static void main(String[] args)throws Exception{
        System.out.println("trial,packet_ms,track_ms,phase,margin,missing_ms,trimmed_ms,median_fill_ms");
        for(int trial=0;trial<12;trial++){
            List<QueueReplay.Packet> packets=new ArrayList<>();
            int duration=0,track=0;
            try(BufferedReader r=new BufferedReader(new FileReader("data/matched/"+trial+".csv"))){
                if(!r.readLine().startsWith("trial,mode,track_ms,packet,"))throw new IOException();
                String line;
                while((line=r.readLine())!=null){
                    String[] f=line.split(",");
                    duration=f[1].equals("1")?20:10;
                    track=Integer.parseInt(f[2]);
                    int i=Integer.parseInt(f[3]);
                    if(i!=packets.size() || trial!=Integer.parseInt(f[0]))throw new IOException();
                    packets.add(new QueueReplay.Packet(i,Double.parseDouble(f[5])/1000,Double.parseDouble(f[6])/1000));
                }
            }
            if(packets.size()*duration!=14000)throw new IOException();
            for(int margin:duration==10?new int[]{16,20,24,30}:new int[]{20})
            for(int phase=0;phase<4;phase++){
                QueueReplay.Queue q=new QueueReplay.Queue("reserve",duration,track,phase){
                    @Override double trimMargin(){return margin==16?super.trimMargin():margin;}
                };
                for(var packet:packets)q.accept(packet);
                Collections.sort(q.fills);
                int n=q.fills.size();
                if(n*duration!=12000)throw new AssertionError();
                System.out.printf(Locale.ROOT,"%d,%d,%d,%d,%d,%.5f,%.5f,%.5f%n",trial,duration,track,phase,margin,
                    q.starved,q.dropped,(q.fills.get(n/2-1)+q.fills.get(n/2))/2);
            }
        }
    }
}
