// Read-only metadata query. Does not initialize or start a stream.
#include <windows.h>
#include <mmdeviceapi.h>
#include <audioclient.h>
#include <wrl/client.h>
#include <cstdio>
using Microsoft::WRL::ComPtr;
static HRESULT query(){
    ComPtr<IMMDeviceEnumerator> e;
    ComPtr<IMMDevice> device;
    ComPtr<IAudioClient3> c;
    HRESULT hr=CoCreateInstance(__uuidof(MMDeviceEnumerator),nullptr,CLSCTX_ALL,IID_PPV_ARGS(&e));
    if(FAILED(hr))return hr;
    hr=e->GetDefaultAudioEndpoint(eRender,eConsole,&device);
    if(FAILED(hr))return hr;
    hr=device->Activate(__uuidof(IAudioClient3),CLSCTX_ALL,nullptr,(void**)c.GetAddressOf());
    if(FAILED(hr))return hr;
    WAVEFORMATEX* format=nullptr;
    UINT32 current=0,normal=0,quantum=0,lo=0,hi=0;
    hr=c->GetCurrentSharedModeEnginePeriod(&format,&current);
    if(FAILED(hr))return hr;
    hr=c->GetSharedModeEnginePeriod(format,&normal,&quantum,&lo,&hi);
    if(SUCCEEDED(hr)){
        puts("sample_rate,current_frames,default_frames,quantum_frames,min_frames,max_frames");
        printf("%lu,%u,%u,%u,%u,%u\n",format->nSamplesPerSec,current,normal,quantum,lo,hi);
    }
    CoTaskMemFree(format);
    return hr;
}
int main(){
    if(FAILED(CoInitializeEx(nullptr,COINIT_MULTITHREADED)))return 1;
    HRESULT hr=query();
    CoUninitialize();
    if(FAILED(hr))fprintf(stderr,"Period query failed %08lx\n",(unsigned long)hr);
    return FAILED(hr)?1:0;
}
