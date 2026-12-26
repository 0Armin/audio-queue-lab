// Windows timing probe. Never read the endpoint's PCM. Encode generated samples only.
#ifndef CAPTURE_STUDY
#define CAPTURE_STUDY
#endif
#define NOMINMAX
#include <windows.h>
#include <mmdeviceapi.h>
#include <audioclient.h>
#include <avrt.h>
#include <mmsystem.h>
#include <wrl/client.h>
#include "opus_bench.cpp"
#pragma comment(lib,"ole32.lib")
#pragma comment(lib,"winmm.lib")
#pragma comment(lib,"avrt.lib")
using Microsoft::WRL::ComPtr;

static double scale;
static double nowUs(){
    LARGE_INTEGER t;
    QueryPerformanceCounter(&t);
    return t.QuadPart*scale;
}
static void require(HRESULT hr){
    if(FAILED(hr)){fprintf(stderr,"Windows error %08lx\n",(unsigned long)hr);exit(2);}
}
struct Lane {
    int n,filled=0;
    double sum=0;
    Sample input[1920];
    unsigned char output[1500];
    Encoder encoder;
    Lane(int size,int bps=128000):n(size),encoder(bps,size,false){}
};
static void trial(IMMDevice* device,int block,bool event,const vector<Sample>& src){
    ComPtr<IAudioClient> client;
    ComPtr<IAudioCaptureClient> cap;
    require(device->Activate(__uuidof(IAudioClient),CLSCTX_ALL,nullptr,(void**)client.GetAddressOf()));
    WAVEFORMATEX fmt{WAVE_FORMAT_PCM,2,48000,192000,4,16,0};
    DWORD flags=AUDCLNT_STREAMFLAGS_LOOPBACK|AUDCLNT_STREAMFLAGS_AUTOCONVERTPCM|AUDCLNT_STREAMFLAGS_SRC_DEFAULT_QUALITY;
    if(event)flags|=AUDCLNT_STREAMFLAGS_EVENTCALLBACK;
    require(client->Initialize(AUDCLNT_SHAREMODE_SHARED,flags,200000,0,&fmt,nullptr));
    HANDLE evt=CreateEventW(nullptr,FALSE,FALSE,nullptr);
    check(evt!=nullptr);
    if(event)require(client->SetEventHandle(evt));
    require(client->GetService(IID_PPV_ARGS(&cap)));
#ifdef SINGLE_LANE
    Lane active(event?480:960,event?176000:128000);
    Lane* lanes[]={&active};
#else
    Lane a(240),b(480),c(960);
    Lane* lanes[]={&a,&b,&c};
    int orders[][3]={{0,1,2},{1,2,0},{2,0,1},{2,1,0},{1,0,2},{0,2,1}};
#endif
    struct Row{int batch,shift,size,lane,pos;double stamp,read,mid,begin,done;DWORD flags;};
    vector<Row> rows;
    rows.reserve(3000);
    int ix=0,framesSeen=0;
    double start=nowUs();
    require(client->Start());
    while(framesSeen<rate*4 && nowUs()-start<6000000){
        UINT32 size=0;
        require(cap->GetNextPacketSize(&size));
        if(!size){
            if(event)check(WaitForSingleObject(evt,25)!=WAIT_FAILED);
            else Sleep(3);
            continue;
        }
        BYTE* ignored=nullptr;
        DWORD status=0;
        UINT64 dev=0,stamp=0;
        HRESULT hr=cap->GetBuffer(&ignored,&size,&status,&dev,&stamp);
        if(hr==AUDCLNT_S_BUFFER_EMPTY)continue;
        require(hr);
        double read=nowUs()-start;
        require(cap->ReleaseBuffer(size));
        double t=stamp/10.-start;
        status&=AUDCLNT_BUFFERFLAGS_DATA_DISCONTINUITY|AUDCLNT_BUFFERFLAGS_TIMESTAMP_ERROR;
        if(!stamp)status|=AUDCLNT_BUFFERFLAGS_TIMESTAMP_ERROR;
        if(status)for(auto lane:lanes){lane->filled=0;lane->sum=0;}
        rows.push_back({ix,framesSeen,int(size),0,0,t,read,0,0,0,status});
#ifdef SINGLE_LANE
        {
            int pos=0;
            auto& lane=active;
#else
        for(int pos=0;pos<3;pos++){
            auto& lane=*lanes[orders[(ix+block)%6][pos]];
#endif
            int offset=0;
            while(offset<int(size)){
                int sample=(framesSeen+offset)%frames;
                int take=min({lane.n-lane.filled,int(size)-offset,frames-sample});
                copy_n(src.data()+2*sample,2*take,lane.input+2*lane.filled);
                lane.sum+=take*(t+(offset+take*.5)/.048);
                lane.filled+=take;
                offset+=take;
                if(lane.filled==lane.n){
                    double begin=nowUs()-start;
                    int bytes=lane.encoder.encode(lane.input,lane.n,lane.output);
                    double done=nowUs()-start;
                    check(bytes>0 && bytes<=1500);
                    rows.push_back({ix,framesSeen+offset,int(size),lane.n/48,pos,t,read,
                                    lane.sum/lane.n,begin,done,status});
                    lane.sum=0;lane.filled=0;
                }
            }
        }
        framesSeen+=size;
        ix++;
    }
    require(client->Stop());
    CloseHandle(evt);
    check(framesSeen>=rate*4);
    for(auto& r:rows)
        printf("%d,%s,%d,%d,%d,%d,%d,%.3f,%.3f,%.3f,%.3f,%.3f,%lu\n",
               block,event?"event":"poll",r.batch,r.shift,r.size,r.lane,r.pos,
               r.stamp,r.read,r.mid,r.begin,r.done,r.flags);
    fflush(stdout);
}
int main(){
    LARGE_INTEGER freq;QueryPerformanceFrequency(&freq);scale=1.e6/freq.QuadPart;
    require(CoInitializeEx(nullptr,COINIT_MULTITHREADED));
    ComPtr<IMMDeviceEnumerator> e;
    ComPtr<IMMDevice> device;
    require(CoCreateInstance(__uuidof(MMDeviceEnumerator),nullptr,CLSCTX_ALL,IID_PPV_ARGS(&e)));
    require(e->GetDefaultAudioEndpoint(eRender,eConsole,&device));
    auto src=signal(1);
    HWAVEOUT wave=nullptr;
    WAVEFORMATEX fmt{WAVE_FORMAT_PCM,2,48000,192000,4,16,0};
    vector<char> zero(192000*54,0);
    WAVEHDR h{};h.lpData=zero.data();h.dwBufferLength=DWORD(zero.size());
    check(waveOutOpen(&wave,WAVE_MAPPER,&fmt,0,0,CALLBACK_NULL)==MMSYSERR_NOERROR);
    check(waveOutPrepareHeader(wave,&h,sizeof(h))==MMSYSERR_NOERROR);
    check(waveOutWrite(wave,&h,sizeof(h))==MMSYSERR_NOERROR);
    Sleep(200);
    check(timeBeginPeriod(1)==TIMERR_NOERROR);
    DWORD index=0;
    HANDLE mmcss=AvSetMmThreadCharacteristicsW(L"Pro Audio",&index);
    check(mmcss!=nullptr);
    puts("block,mode,batch,frame,frames,packet_ms,order,stamp_us,read_us,mid_us,begin_us,done_us,flags");
    for(int i=0;i<8;i++)trial(device.Get(),i,"ABBAABBA"[i]=='B',src);
    AvRevertMmThreadCharacteristics(mmcss);
    timeEndPeriod(1);
    waveOutReset(wave);
    waveOutUnprepareHeader(wave,&h,sizeof(h));
    waveOutClose(wave);
    device.Reset();e.Reset();CoUninitialize();
}
