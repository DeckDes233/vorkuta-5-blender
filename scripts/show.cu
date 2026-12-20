#define NOMINMAX
#include <windows.h>
#include <cuda.h>
#include <cuda_runtime.h>
#include "nvEncodeAPI.h"
#include <cstdio>
#include <cstdlib>
#include <cmath>
#define API extern "C" __declspec(dllexport)
#define CK(a) {int r=(int)(a); if(r){fprintf(stderr,"ERROR %s %d:%d\n",#a,__LINE__,r);fflush(stderr);exit(5);}}
NV_ENCODE_API_FUNCTION_LIST nv={NV_ENCODE_API_FUNCTION_LIST_VER};
void* enc;
struct Buffer{unsigned char* ptr;NV_ENC_REGISTERED_PTR reg;NV_ENC_INPUT_PTR map;NV_ENC_OUTPUT_PTR out;};
Buffer bufs[5];
int w,h,pitch,n,done;
FILE* file;
uchar4 *pages[14];
unsigned short *dep[2];float *dust[2];
struct Cam{float mat[12],f,vol[7];int id;};Cam cameras[2];
struct Shot{Cam c;uchar4 *a,*b;float *dust;float v,light,age,wind;};
struct Row{uchar4* page;int x,y,w,h;float a;};
API void init(int size,int rate,int fps){
 w=size;h=w*9/16;int outFps=fps>0?fps:24;
 CK(cudaFree(0));CUcontext ctx;CK(cuCtxGetCurrent(&ctx));
 auto lib=LoadLibraryA("nvEncodeAPI64.dll");
 auto api=(NVENCSTATUS (NVENCAPI*)(NV_ENCODE_API_FUNCTION_LIST*))GetProcAddress(lib,"NvEncodeAPICreateInstance");
 CK(api(&nv));NV_ENC_OPEN_ENCODE_SESSION_EX_PARAMS o={NV_ENC_OPEN_ENCODE_SESSION_EX_PARAMS_VER};
 o.device=ctx;o.deviceType=NV_ENC_DEVICE_TYPE_CUDA;o.apiVersion=NVENCAPI_VERSION;
 CK(nv.nvEncOpenEncodeSessionEx(&o,&enc));
 NV_ENC_INITIALIZE_PARAMS p={NV_ENC_INITIALIZE_PARAMS_VER};
 p.encodeGUID=w==3840?NV_ENC_CODEC_HEVC_GUID:NV_ENC_CODEC_H264_GUID;
 p.presetGUID=w==3840?NV_ENC_PRESET_P2_GUID:NV_ENC_PRESET_P1_GUID;
 p.encodeWidth=p.darWidth=w;p.encodeHeight=p.darHeight=h;
 p.frameRateNum=outFps;p.frameRateDen=1;p.enablePTD=1;p.tuningInfo=NV_ENC_TUNING_INFO_HIGH_QUALITY;
 NV_ENC_PRESET_CONFIG preset={NV_ENC_PRESET_CONFIG_VER};preset.presetCfg.version=NV_ENC_CONFIG_VER;
 CK(nv.nvEncGetEncodePresetConfigEx(enc,p.encodeGUID,p.presetGUID,p.tuningInfo,&preset));
 NV_ENC_CONFIG &c=preset.presetCfg;c.frameIntervalP=1;c.gopLength=outFps*4;c.rcParams.enableLookahead=0;
 c.rcParams.rateControlMode=NV_ENC_PARAMS_RC_VBR;c.rcParams.averageBitRate=rate;c.rcParams.maxBitRate=rate*2;
 c.rcParams.targetQuality=w==3840?19:21;c.rcParams.enableAQ=1;c.rcParams.aqStrength=6;
 auto &a=c.encodeCodecConfig.hevcConfig;auto &b=c.encodeCodecConfig.h264Config;
 auto &v=w==3840?a.hevcVUIParameters:b.h264VUIParameters;
 v.videoSignalTypePresentFlag=v.colourDescriptionPresentFlag=1;v.videoFullRangeFlag=0;v.videoFormat=(NV_ENC_VUI_VIDEO_FORMAT)5;
 v.colourPrimaries=(NV_ENC_VUI_COLOR_PRIMARIES)1;v.colourMatrix=(NV_ENC_VUI_MATRIX_COEFFS)1;v.transferCharacteristics=(NV_ENC_VUI_TRANSFER_CHARACTERISTIC)1;
 if(w==3840){a.repeatSPSPPS=1;a.idrPeriod=outFps*4;}else{b.repeatSPSPPS=1;b.idrPeriod=outFps*4;}
 p.encodeConfig=&c;CK(nv.nvEncInitializeEncoder(enc,&p));
 for(auto &u:bufs){
  size_t s;CK(cudaMallocPitch(&u.ptr,&s,w,h*3/2));pitch=int(s);
  NV_ENC_REGISTER_RESOURCE z={NV_ENC_REGISTER_RESOURCE_VER};
  z.resourceType=NV_ENC_INPUT_RESOURCE_TYPE_CUDADEVICEPTR;z.resourceToRegister=u.ptr;z.width=w;z.height=h;z.pitch=pitch;z.bufferFormat=NV_ENC_BUFFER_FORMAT_NV12;
  CK(nv.nvEncRegisterResource(enc,&z));u.reg=z.registeredResource;
  NV_ENC_CREATE_BITSTREAM_BUFFER bs={NV_ENC_CREATE_BITSTREAM_BUFFER_VER};CK(nv.nvEncCreateBitstreamBuffer(enc,&bs));u.out=bs.bitstreamBuffer;
 }
 for(auto &i:pages) CK(cudaMalloc(&i,3840*2160*4));
 for(int k=0;k<2;k++){CK(cudaMalloc(&dep[k],3840*2160*2));CK(cudaMalloc(&dust[k],w*h*4));}
}
void flushone(){
 Buffer &u=bufs[done++%5];NV_ENC_LOCK_BITSTREAM lb={NV_ENC_LOCK_BITSTREAM_VER};lb.outputBitstream=u.out;
 CK(nv.nvEncLockBitstream(enc,&lb));if(fwrite(lb.bitstreamBufferPtr,1,lb.bitstreamSizeInBytes,file)!=lb.bitstreamSizeInBytes)exit(6);
 CK(nv.nvEncUnlockBitstream(enc,u.out));CK(nv.nvEncUnmapInputResource(enc,u.map));
}
API void start(const wchar_t* path){file=_wfopen(path,L"wb");if(!file)exit(4);done=n=0;}
API void finish(){while(done<n)flushone();fclose(file);}
API void load(int id,void* host,int len){CK(cudaMemcpy(pages[id],host,len,cudaMemcpyHostToDevice));}
API void camera(int id,int sc,float* data,void* depth){
 auto &a=cameras[id];memcpy(&a,data,20*4);a.id=sc;CK(cudaMemcpy(dep[id],depth,3840*2160*2,cudaMemcpyHostToDevice));
}
__device__ float smooth(float x){x=__saturatef(x);return x*x*(3-2*x);}
__device__ float rnd(unsigned int x){x^=x>>16;x*=0x7feb352d;x^=x>>15;x*=0x846ca68b;x^=x>>16;return (x>>8)*(1.f/16777216.f);}
__device__ float ramp(float x,float w0){
 if(x<0)return 0;if(x>w0)return x-.5f*w0;
 float u=x/w0;return w0*u*u*u*(1-.5f*u);
}
__global__ void storm(Cam c,unsigned short *z,float *buf,float t,float wind,int W,float rev){
 int j=threadIdx.x+blockIdx.x*blockDim.x;if(j>=int(c.vol[6]))return;
 int i=c.id;unsigned k=j*17+36183*i;float p=rnd(k),q=rnd(k+1),r=rnd(k+2),s=rnd(k+3),a=rnd(k+4);
 float X=c.vol[0]+p*(c.vol[1]-c.vol[0]),Y=c.vol[2]+q*(c.vol[3]-c.vol[2]);
 float len=c.vol[5]-c.vol[4];float ph=a*6.283185f;
 float d0=-(c.mat[8]*X+c.mat[9]*Y+c.mat[10]*(c.vol[5]+c.vol[4])*.5f+c.mat[11]);
 float tau=t;
 if(i==9){float rel=rev-10*__saturatef((d0-1)*.08f)-2*s; tau=t-ramp(rel,6+3*s)-(.46f+.27f*rnd(k+9))*ramp(rel-11,9+5*a);}
 bool dirt=i==8 || i==6||i==13;
 float drift=dirt?.18f:.65f;
 if(i==3||i==7||i==10||i==11)drift=.78f;
 X+=drift*(.31f*sinf((.75f+p*.27f)*t+ph)+.84f*wind+.54f*sinf(.13f*t+ph));
 Y+=drift*.29f*cosf((.55f+r*.21f)*t+ph);
 float zz=r-tau*(.29f+.43f*s)*(dirt?.048f:1.f)/len+.007f*sinf(.13f*t+ph);
 zz-=floorf(zz);float Z=c.vol[4]+zz*len;
 float *m=c.mat;float D=-(m[8]*X+m[9]*Y+m[10]*Z+m[11]);if(D<.74f)return;
 float x=W*(.5f+c.f*(m[0]*X+m[1]*Y+m[2]*Z+m[3])/D);
 float y=W*(.28125f-c.f*(m[4]*X+m[5]*Y+m[6]*Z+m[7])/D);
 int H=W*9/16;if(x<0||x>=W||y<0||y>=H)return;
 float fade=smooth((D-.74f)*1.1f)*smooth(zz*14)*smooth((1-zz)*14);
 float radius=fminf(13.f,1.48f+(6.6f+9.4f*rnd(k+7))/D)*(W/3840.f)*(i==9?1.33f:1.f);
 float alpha=(dirt?.18f:i==9?.80f:(i==11||i==3||i==7)?.51f:.27f)*fade*(.46f+.54f*a)*(.76f+.22f*sinf(t*.73f+ph));
 if(i==9)alpha*=1-.41f*smooth((rev-160)/82);
 int span=ceilf(1.7f*radius);float inv=1.55f/(radius*radius+.3f);
 for(int v=int(y)-span;v<=int(y)+span;v++)for(int u=int(x)-span;u<=int(x)+span;u++){
  if(u<0||u>=W||v<0||v>=H)continue;int scale=3840/W;float depth=z[(v*3840+u)*scale]*.005f;
  if(depth>.01f&&depth<D-.025f)continue;
  float dx=u+.5f-x,dy=v+.5f-y;atomicAdd(buf+v*W+u,alpha*__expf(-(dx*dx+dy*dy)*inv));
 }
}
__device__ float3 rgb(uchar4 c){return make_float3(c.x,c.y,c.z);}
__device__ float3 mix(float3 a,float3 b,float k){return make_float3(a.x+(b.x-a.x)*k,a.y+(b.y-a.y)*k,a.z+(b.z-a.z)*k);}
__device__ float3 mul(float3 a,float k){return make_float3(a.x*k,a.y*k,a.z*k);}
__device__ float3 plate(uchar4* a,int j,int W){
 if(W==3840)return rgb(a[j]);
 return mix(mix(rgb(a[j]),rgb(a[j+1]),.5f),mix(rgb(a[j+3840]),rgb(a[j+3841]),.5f),.5f);
}
__device__ float3 view(Shot m,int x,int y,int W,int j){
 int i=m.c.id;float3 c=mix(plate(m.a,j,W),plate(m.b,j,W),m.v);
 float u=x/float(W),v=y*1.7777778f/W;
 if(i==9){
  float sky=1-smooth((v-.38f)*15);float cloud=__expf(-130*(v-.394f)*(v-.394f));
  float L=smooth(m.light/31),warm=smooth((m.light-19)/28);
  float mask=sky*smooth((c.x-c.z+36)/92);
  c=mix(c,make_float3(c.x*.26f+12,c.y*.465f+19,c.z*.81f+32),mask*(1-.82f*L));
  c=mul(c,.81f+.22f*L);
  c.x+=cloud*sky*warm*11;c.y+=cloud*sky*warm*6;
  float sun=smooth((m.age-1548.4f)/32.f);float dx=(u-.455f),dy=(v-.425f+sun*.057f)*.5625f;
  float beam=sun*__expf(-65*dx*dx-173*dy*dy);
  float disc=sun*__expf(-1800*dx*dx-7500*dy*dy)*sky;
  c.x+=40*beam+20*disc;c.y+=31*beam+26*disc;c.z+=18*beam+19*disc;
  c=mix(c,make_float3(185,192,218),.07f*(1-L)*cloud);
 }
 if(i==7)c=mul(c,.91f);
 if(i==8){float wash=smooth((m.age-394.f)/16.f);c=mul(c,1+.006f*sinf(m.age*15.78f)+.021f*m.wind+.056f*wash);c=mix(c,make_float3(220,218,213),.41f*wash*smooth((c.y-100)/71));}
 // Quiet physical cues keep long fixed shots from becoming a frozen plate.
 // The amplitudes stay below a visible exposure jump and use incommensurate periods.
 float breathe=.0031f*sinf(m.age*.371f+1.2f)+.0021f*sinf(m.age*.117f+.4f);
 if(i==1){
  float curtain=__saturatef((.34f-u)*8.)+__saturatef((u-.72f)*8.);
  c=mul(c,1.+breathe*curtain);
 }
 if(i==4||i==13)c=mul(c,1.+breathe*.72f);
 // Scene-specific practicals. These are low-amplitude exposure changes that
 // read as failing fluorescents, sodium lamps and receiver glow instead of a
 // synthetic global filter.
 float practical=.0038f*sinf(m.age*.73f+i*.41f)+.0024f*sinf(m.age*1.91f+i*.17f);
 if(i==5||i==10||i==11)c=mul(c,1.+practical*2.2f);
 if(i==6||i==7)c=mul(c,1.+practical*.82f);
 if(i==13){c=mul(c,1.+practical*1.55f);c.x+=1.5f*__saturatef(sinf(m.age*.47f+1.3f));}
 if(i==3||i==7||i==11)c=mul(c,1.+.0018f*sinf(m.age*.29f+2.4f));
 if(i==9){
  float beacon=__saturatef((u-.72f)*7.)*__saturatef((.99f-u)*7.)*__saturatef((.74f-v)*5.)*__saturatef((v-.30f)*5.);
  float glow=.006f*(.5f+.5f*sinf(m.age*.47f+2.1f))+.002f*sinf(m.age*.19f);
  c=mul(c,1.+beacon*glow);
 }
 float f=__saturatef(m.dust[y*W+x]);return mix(c,make_float3(227,235,248),f);
}
__device__ float3 overlay(float3 c,Row r,int x,int y,int W){
 int a=x*(3840/W)-r.x,b=y*(3840/W)-r.y;
 if(a<0||b<0||a>=r.w||b>=r.h)return c;
 uchar4 z=r.page[b*r.w+a];return mix(c,rgb(z),r.a*z.w/255);
}
__device__ unsigned char byte0(float x){return __float2uint_rn(fmaxf(0,fminf(x,255.f)));}
__global__ void film(Shot a,Shot b,Row label,Row bar,Row prop,Row next,float blend,float fade,float progress,float response,int W,int H,int pitch,unsigned char* out){
 int x=(blockIdx.x*blockDim.x+threadIdx.x)*2,y=(blockIdx.y*blockDim.y+threadIdx.y)*2;
 if(x>=W||y>=H)return;float cb=0,cr=0;
 #pragma unroll
 for(int k=0;k<4;k++){
  int u=x+(k&1),v=y+(k>>1);int scale=3840/W;
  // Handheld camera motion is subpixel at 4K and slightly more visible in HD.
  // Two incommensurate low-frequency terms avoid a mechanical loop.
  float shake=.86f*(1.f-.35f*(a.c.id==9))*(W==3840?1.f:1.12f);
  float sx=shake*(sinf(a.age*.71f+1.4f)+.31f*sinf(a.age*2.37f+.2f));
  float sy=shake*.72f*(sinf(a.age*.59f+2.1f)+.27f*sinf(a.age*1.91f+.7f));
  int shiftA=(a.c.id==12)?40:0;int shiftB=(b.c.id==12)?40:0;
  // Final-draft camera policy is a single measured view per scene.  Keep only
  // the operator's low-frequency handheld movement, with no editorial push-in.
  float uu=u+sx;
  float vv=v+sy;
  int baseU=max(0,min(3839,int(uu*scale)));int sv=max(0,min(2159,int(vv*scale)));
  int su=max(0,min(3839,baseU+shiftA));int j=sv*3840+su;
  float edgeW=60.f*(W/1920.f);float edge=smooth((u-(W-edgeW))/edgeW);
  float3 c=view(a,u,v,W,j);
  if(a.c.id==12 && shiftA)c=mix(c,view(a,u,v,W,sv*3840+baseU),edge);
  if(prop.w)c=overlay(c,prop,u,v,W);
  if(blend>0){int suB=max(0,min(3839,baseU+shiftB));float3 d=view(b,u,v,W,sv*3840+suB);if(b.c.id==12 && shiftB)d=mix(d,view(b,u,v,W,sv*3840+baseU),edge);if(next.w)d=overlay(d,next,u,v,W);c=mix(c,d,blend);}
  if(label.w)c=overlay(c,label,u,v,W);
  if(bar.w)c=overlay(c,bar,u,v,W);
  // A fine, translucent lower progress line replaces the paper cards.
  // It stays inside the safe area and follows the active track in real time.
  if(progress>=0.f){
   float yy=H-30.f, left=(bar.w?bar.x+82.f:W*.075f)*(W/3840.f), right=(bar.w?bar.x+bar.w-82.f:W*.925f)*(W/3840.f);
   float amp=__saturatef(response), marker=left+(right-left)*progress;
   float dx=fabsf(v-yy);
   if(u>=left && u<=right){
    float f=(u-left)/(right-left);float a0=f<=progress?.64f:.18f;
    float thickness=1.15f+1.65f*amp;
    if(dx<thickness)c=mix(c,make_float3(225.,218.,205.),a0*(1.-dx/thickness*.35f));
    if(dx<8.f+6.f*amp){
     float halo=__expf(-fabsf(u-marker)*.055f)*(.08f+.22f*amp);
     c=mix(c,make_float3(232.,184.,130.),halo);
    }
   }
   float md=fabsf(u-marker), mh=2.1f+5.2f*amp;
   if(md<mh && dx<7.f+7.f*amp){
    float pulse=(1.f-md/mh)*(.24f+.38f*amp);
    c=mix(c,make_float3(214.,91.,64.),pulse);
   }
  }
  c=mul(c,fade);
  float Y=.2126f*c.x+.7152f*c.y+.0722f*c.z;
  out[v*pitch+u]=byte0(16.f+.858824f*Y+(.72f*rnd(j)-.36f));
  cb+=c.z-Y;cr+=c.x-Y;
 }
 unsigned char* uv=out+(H+y/2)*pitch+x;uv[0]=byte0(128+.11835f*cb);uv[1]=byte0(128+.13946f*cr);
}
Row row(float *q){return {pages[int(*q)],int(q[1]),int(q[2]),int(q[3]),int(q[4]),q[5]};}
Shot shot(float *q){
 int k=int(*q);auto c=cameras[k];CK(cudaMemsetAsync(dust[k],0,w*h*4));
 if(c.vol[6]>0)storm<<<(int(c.vol[6])+127)/128,128>>>(c,dep[k],dust[k],q[5],q[6],w,q[7]);
 return {c,pages[int(q[1])],pages[int(q[2])],dust[k],q[3],q[4],q[5],q[6]};
}
API void frame(float* q){
 if(n-done>=5)flushone();
 auto &u=bufs[n%5];auto a=shot(q),b=q[16]>0?shot(q+8):a;
 dim3 block(16,8),grid((w+31)/32,(h+15)/16);
 film<<<grid,block>>>(a,b,row(q+18),row(q+24),row(q+30),row(q+36),q[16],q[17],q[42],q[43],w,h,pitch,u.ptr);CK(cudaGetLastError());
 NV_ENC_MAP_INPUT_RESOURCE m={NV_ENC_MAP_INPUT_RESOURCE_VER};m.registeredResource=u.reg;CK(nv.nvEncMapInputResource(enc,&m));u.map=m.mappedResource;
 NV_ENC_PIC_PARAMS p={NV_ENC_PIC_PARAMS_VER};
 p.inputBuffer=u.map;p.bufferFmt=NV_ENC_BUFFER_FORMAT_NV12;p.inputWidth=w;p.inputHeight=h;p.inputPitch=pitch;p.outputBitstream=u.out;
 p.inputTimeStamp=n;p.pictureStruct=NV_ENC_PIC_STRUCT_FRAME;
 if(!n)p.encodePicFlags=NV_ENC_PIC_FLAG_FORCEIDR|NV_ENC_PIC_FLAG_OUTPUT_SPSPPS;
 CK(nv.nvEncEncodePicture(enc,&p));n++;
}

