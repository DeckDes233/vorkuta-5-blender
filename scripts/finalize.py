from base import *
import re,subprocess,shutil,os
FPS = int(os.getenv("VORKUTA_FPS", "24"))
def cat(src,ext,out):
    fs=sorted([p for p in src.glob('*'+ext) if re.match(r'^\d{6}'+re.escape(ext)+r'$',p.name)],key=lambda p:p.name)
    if not fs:raise FileNotFoundError(src)
    with open(src/(out+'.stream'),'wb') as z:
        for p in fs:
            with open(p,'rb') as f:shutil.copyfileobj(f,z,1024*1024)
    return src/(out+'.stream')
def mux(name,stream,codec,audio):
    out=R/'masters'/name
    args=[FF,'-nostdin','-hide_banner','-y','-framerate',str(FPS),'-i',str(stream),'-i',str(audio),'-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-b:a','320k','-ar','48000','-ac','2','-movflags','+faststart','-metadata','title=Vorkuta-5 | От полярной ночи к рассвету','-metadata',f'comment=SDR Rec.709, {FPS} fps, 48 kHz stereo',str(out)]
    subprocess.run(args,check=True)
    stream.unlink()
    return out
if __name__=='__main__':
    root=S
    # Prefer the full spatial final mix. Fall back only while it is still being built.
    audio=next((R/'masters'/name for name in ('Film_audio_spatial_final.m4a','Film_audio.m4a') if (R/'masters'/name).exists()),None)
    if audio is None: raise FileNotFoundError('no final audio mix in masters/')
    if (root/'1920').exists():
        h=cat(root/'1920','.h264','Vorkuta5_HD')
        mux('Vorkuta5_HD.mp4',h,'h264',audio)
    if (root/'3840').exists():
        u=cat(root/'3840','.hevc','Vorkuta5_4K')
        mux('Vorkuta5_4K.mp4',u,'hevc',audio)
    print('finalized',time.ctime(),'audio',audio)

