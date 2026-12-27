// Standalone C++17 benchmark. Build with libopus and its include directory.
#include <opus.h>
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>
using namespace std;
using Clock=chrono::steady_clock;
using Sample=opus_int16;
constexpr int rate=48000,frames=rate*3;
static void check(bool ok){if(!ok){fprintf(stderr,"codec check failed\n");exit(1);}}
#ifndef EXTERNAL_ENCODER
struct Encoder {
    OpusEncoder* e;
    Encoder(int bps,int,bool){
        int err;
        e=opus_encoder_create(rate,2,OPUS_APPLICATION_RESTRICTED_LOWDELAY,&err);
        check(e && err==OPUS_OK);
        check(opus_encoder_ctl(e,OPUS_SET_BITRATE(bps))==OPUS_OK);
        check(opus_encoder_ctl(e,OPUS_SET_VBR(0))==OPUS_OK);
        check(opus_encoder_ctl(e,OPUS_SET_COMPLEXITY(10))==OPUS_OK);
    }
    int encode(const Sample* x,int n,unsigned char* out){
        return opus_encode(e,x,n,out,1500);
    }
    ~Encoder(){opus_encoder_destroy(e);}
};
#endif
struct Decoder{
    OpusDecoder* d;
    Decoder(){int err;d=opus_decoder_create(rate,2,&err);check(d && err==OPUS_OK);}
    ~Decoder(){opus_decoder_destroy(d);}
};
static vector<Sample> signal(int kind){
    vector<Sample> x(2*frames);
    uint32_t state=71391;
    double lp[2]={},phase=0;
    for(int i=0;i<frames;i++){
        double t=double(i)/rate;
        phase+=6.28318530718*(155+53*sin(13*t))/rate;
        for(int ch=0;ch<2;ch++){
            state=1664525u*state+1013904223u;
            double noise=state/2147483648.-1;
            lp[ch]=.89*lp[ch]+.11*noise;
            double v=0;
            if(kind==0){
                for(int h=1;h<=18;h++)v+=sin(h*(phase+.012*ch))/h;
                v=.27*v*(.75+.23*sin(19*t+ch))+.012*noise;
            }else if(kind==1){
                v=1.3*lp[ch]+.08*noise;
            }else{
                double age=(i+ch*39)%5101;
                v=.83*noise*exp(-age/390.)+.18*sin(phase*3)*exp(-age/1700.);
            }
            x[2*i+ch]=Sample(lround(32000*clamp(v,-1.,1.)));
        }
    }
    return x;
}
static int lagTest(int n,int bps,bool wire,const vector<Sample>& x){
    Encoder e(bps,n,wire);Decoder d;
    vector<Sample> y(x.size());
    unsigned char buf[1500];
    for(int i=0;i<rate/2;i+=n){
        int bytes=e.encode(&x[2*i],n,buf);
        check(bytes>0 && opus_decode(d.d,buf,bytes,&y[2*i],n,0)==n);
    }
    double best=-1e30;
    int delay=-1;
    for(int lag=0;lag<=480;lag++){
        double dot=0;
        for(int i=4800;i<18000;i++)dot+=double(x[2*i])*y[2*(i+lag)];
        if(dot>best){best=dot;delay=lag;}
    }
    check(delay>0 && delay<480);
    return delay;
}
static void run(int round,int kind,int budget,int n,int delay,const vector<Sample>& x){
    int bps=budget>1?budget:(budget?144000-40*8*(rate/n):128000);
    Encoder e(bps,n,budget==1);Decoder d;
    vector<Sample> y(x.size());
    unsigned char buf[1500];
    vector<double> enc,dec;
    int total=0;
    for(int i=0;i<frames;i+=n){
        auto t=Clock::now();
        int bytes=e.encode(&x[2*i],n,buf);
        auto u=Clock::now();
        check(bytes>0 && bytes<=1500);
        int got=opus_decode(d.d,buf,bytes,&y[2*i],n,0);
        auto v=Clock::now();
        check(got==n && opus_packet_get_samples_per_frame(buf,rate)*opus_packet_get_nb_frames(buf,bytes)==n);
        if(i>=rate/2){
            enc.push_back(chrono::duration<double,micro>(u-t).count());
            dec.push_back(chrono::duration<double,micro>(v-u).count());
            total+=bytes;
        }
    }
    double power=0,err=0;
    for(int i=rate/2*2;i<(frames-delay)*2;i++){
        double a=x[i],diff=a-y[i+2*delay];
        power+=a*a;err+=diff*diff;
    }
    // Lag-aligned waveform SNR penalizes phase differences even when they are inaudible.
    check(power>0 && err>0);
    auto stats=[](vector<double>& times){
        sort(times.begin(),times.end());
        double sum=0;
        for(auto t:times)sum+=t;
        printf(",%.4f,%.4f,%.4f",sum/times.size(),times[(times.size()*95-1)/100],sum/2500.);
    };
    printf("%d,%s,%s,%d,%d,%d,%d,%.4f,%.4f,%.4f",round,
        array<const char*,3>{"harmonic","noise","transient"}[kind],
        budget>1?"sweep":(budget?"wire":"encoder"),n/48,bps,delay,int(enc.size()),total*8/2500.,
        (total+40*enc.size())*8/2500.,10*log10(power/err));
    stats(enc);stats(dec);puts("");
}
#ifndef CAPTURE_STUDY
int main(int argc,char** argv){
    fprintf(stderr,"%s\n",opus_get_version_string());
    vector<vector<Sample>> signals;
    for(int i=0;i<3;i++)signals.push_back(signal(i));
    int lag[2][3];
    for(int b=0;b<2;b++)for(int k=0;k<3;k++){
        int n=240<<k;
        lag[b][k]=lagTest(n,b?144000-320*(rate/n):128000,b!=0,signals[1]);
    }
    puts("round,signal,budget,packet_ms,target_bps,lag_samples,packets,opus_kbps,wire_kbps,snr_db,enc_mean_us,enc_p95_us,enc_ms_s,dec_mean_us,dec_p95_us,dec_ms_s");
    if(argc==2 && string(argv[1])=="sweep"){
        for(int bps:{128000,144000,160000,176000,192000}){
            int delay=lagTest(480,bps,false,signals[1]);
            for(int i=0;i<3;i++)run(0,i,bps,480,delay,signals[i]);
        }
        return 0;
    }
    int order[]={0,1,2},round=0;
    do{
        for(int i=0;i<3;i++)for(int j=0;j<2;j++)for(int k:order){
            int b=(round+j)%2;
            run(round,(round+i)%3,b,240<<k,lag[b][k],signals[(round+i)%3]);
        }
        round++;
    }while(next_permutation(order,order+3));
}
#endif
