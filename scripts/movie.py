from base import *
import ctypes as c,bisect,cv2 as cv
from PIL import Image
from functools import lru_cache
from math import sin,cos,pi,tau
T=read('master_timeline.json');g=T['scenes'];ev=T['events'];cues=read('graphics/cues.json');bars=read('graphics/bars.json');audio_response=np.load('qc/audio_response.npy',mmap_mode='r')
BASE_FPS=24.0
FPS=int(os.getenv('VORKUTA_FPS','24'))
chapter_cues=[x for x in cues if Path(x['file']).name.startswith('Ch')]
ends_sec=[x['start_frame']/BASE_FPS for x in g]
M={i:read(f'manifest/optics{i}.json') for i in range(1,14)}
def smooth(t):
    t=max(0,min(1,t));return t*t*(3.-2*t)
def xy(i,p):
    x,y,z=np.array(M[i]['view'])[:3]@np.array([*p,1])
    return np.array([1920,1080])+np.array([x,-y])*3840*M[i]['f']/(-z)
def cached(i,k):return np.memmap(S/f'light{i}/{k}.rgba','uint8','r',(0),shape=(2160,3840,4))
def clockpos(i):
    pos=np.array((3.148,4.354,2.829) if i==4 else (16.9468,3.17,8.713))
    r=.218 if i==4 else .183
    x=xy(i,pos);right=xy(i,pos+np.array((r,0,0) if i==4 else (0,-r,0)))-x
    up=xy(i,pos+(0,0,r))-x
    return x,right,up
def rect(img,x,y,ch,k=1):
    img=np.ascontiguousarray(img);dll.load(ch,c.c_void_p(img.ctypes.data),img.nbytes)
    return [ch,x,y,img.shape[1],img.shape[0],k]
@lru_cache(12)
def face(i,p,x,y,z):
    raw=np.asarray(cached(i,p)); im=np.zeros((2*z,2*z,4),dtype='u1')
    x0=max(0,x-z);x1=min(3840,x+z);y0=max(0,y-z);y1=min(2160,y+z)
    if x1>x0 and y1>y0:
        im[y0-y+z:y1-y+z,x0-x+z:x1-x+z]=raw[y0:y1,x0:x1]
    yy,xx=np.mgrid[-z:z,-z:z];rad=np.hypot(xx,yy)
    inside=rad<z*.716
    gray=cv.cvtColor(im,cv.COLOR_RGBA2GRAY)
    mask=(gray<np.percentile(gray[inside],65)*.82)&(rad<z*.84)
    mask=cv.dilate(mask.astype('u1'),np.ones((5,5),'u1'))
    im[:,:,:3]=cv.inpaint(im[:,:,:3],mask,6,cv.INPAINT_TELEA)
    im[:,:,3]=np.clip((.84*z-rad)*80,0,255)
    return im
def clock(i,t,ch,j,l):
    origin,side,up=clockpos(i)
    x,y=map(round,origin);z=int(max(np.linalg.norm(side),np.linalg.norm(up))*1.14)
    im=cv.addWeighted(face(i,j,x,y,z),1-l,face(i,j+1,x,y,z),l,0)
    u=t+((8*60+17)*60+10 if i==4 else (10*60+34)*60+40)
    for k,a,length,th,col in [(0,u/43200,.51,.039,(28,27,24,255)),(1,u/3600,.78,.028,(30,31,29,255)),(2,(int(u)+smooth((u%1)*8))/60,1,.012,(129,35,28,255))]:
        v=side*sin(a*tau)+up*cos(a*tau)
        pt=lambda r:tuple(np.rint((v*r+z)*16).astype(int))
        cv.line(im,pt(-.18 if k==2 else -.1),pt(length),col,max(2,int(th*z)),cv.LINE_AA,4)
    cv.circle(im,(z,z),int(z*.034),(66,49,43,255),-1,cv.LINE_AA)
    return rect(im,x-z,y-z,ch)
@lru_cache(6)
def filmprint(s):
    # project through camera onto the measured screen plane
    points=np.float32([xy(8,(x,7.227,z)) for x,z in [(-4.635,4.92),(4.635,4.92),(4.635,1),(-4.635,1)]])
    x,y,w,h=cv.boundingRect(points)
    x=max(x,0);y=max(y,0);w=min(w,3840-x);h=min(h,2160-y)
    src=np.float32([[0,268],[3839,268],[3839,1892],[0,1892]])
    mat=cv.getPerspectiveTransform(src,points-[np.float32(x),np.float32(y)])
    a=cached(s,5)
    gray=cv.cvtColor(a,cv.COLOR_RGBA2GRAY)
    im=cv.warpPerspective(gray,mat,(w,h))
    poster=cv.cvtColor(im,cv.COLOR_GRAY2RGBA)
    for k,co in enumerate([1.,.948,.91]):poster[:,:,k]=np.clip((im.astype('f4')*.69+87)*co,0,238)
    alpha=np.zeros((h,w),'u1');cv.fillConvexPoly(alpha,(points-[x,y]).astype('i4'),255)
    poster[:,:,3]=cv.GaussianBlur(alpha,(13,13),3)
    return poster,x,y
def init(W):
    global dll,pages,slots,title_rows,bar_rows,screenid,ops
    if os.name=='nt':
        cuda_bin=Path('C:/Program Files/NVIDIA GPU Computing Toolkit/CUDA/v12.1/bin')
        if cuda_bin.exists(): os.add_dll_directory(str(cuda_bin))
    dll=c.CDLL(str(R/'scripts/show.dll'))
    dll.init(W,28000000 if W==3840 else 3650000,FPS)
    pages={};slots={};title_rows={};bar_rows={};screenid={};ops={}
def page(i,k,slot):
    z=slot*3+k%3
    key=(i,k)
    if pages.get(z)!=key:
        buf=cached(i,k);dll.load(z,c.c_void_p(buf.ctypes.data),buf.nbytes);pages[z]=key
    return z
def state(idx,t,slot_override=None,angle_override=None):
    sc=g[idx];i=sc['idx'];slot=min(idx,12)%2 if slot_override is None else slot_override
    if slots.get(slot)!=i:
        m=M[i];v=m['volume'] or [15.4,16.4,3.,6.,7.,9.,50]
        if i==6:v=[-1.5,2.,-.1,3.14,.7,3.,153]
        if i==8:v[-1]=384
        data=(c.c_float*20)(*np.array(m['view'])[:3].ravel(),m['f'],*v)
        d=np.memmap(S/f'light{i}/dep','u2','r')
        dll.camera(slot,i,data,c.c_void_p(d.ctypes.data));slots[slot]=i
    age=t-ends_sec[min(idx,12)];u=(t-ends_sec[idx])/(sc['end_frame']/BASE_FPS-ends_sec[idx])
    # Final-draft policy: every scene stays on its measured MAIN plate.  The
    # compositor still adds the physical weather and handheld motion below.
    angle=0
    a,b=sc['light_seconds'];z=12*(.53*min(1,max(0,u))+.47*smooth(u))
    sec0=a+(b-a)*z/12
    if i==9:
        xx=ev['tower'];yy=[-6,1,7,14,22,25,28,33,41,55,57]
        k=max(0,bisect.bisect(xx,t)-1)
        if k>=10:sec0=57+smooth((t-xx[-1])/255)
        else:
            du=(t-xx[k])/(xx[k+1]-xx[k]);sec0=yy[k]+(yy[k+1]-yy[k])*(du*.65+.35*smooth(du))
        z=max(0,min(32,(sec0+6)*.5))
    j=min(31 if i==9 else 11,int(z));l=z-j
    per1,per2=sc['gust_periods']
    wind=.36*sin(tau*age/per1)+.26*sin(tau*age/per2)+.18*sin(age*.09545)+.19*sin(age*.043)
    act=[slot,page(i,j,slot),page(i,j+1,slot),l,sec0,age,wind,t-ev['reverse']]
    prop=[0]*6
    if i in [4,13]:prop=clock(i,age,8+slot,j,l)
    if i==8:
        marks=ev['cinema'];ix=bisect.bisect(marks,t)-1
        if 1<=ix<=4:
            s=[3,2,4,6,1][ix];alpha=smooth((t-marks[ix])/1.6)*smooth((marks[ix+1]-t)/1.6)
            if screenid.get(slot)!=s:
                im,x,y=filmprint(s);ops[slot]=rect(im,x,y,8+slot);screenid[slot]=s
            prop=ops[slot][:5]+[alpha*(.964+.018*sin(t*24.57)+.014*sin(t*8.274))]
    return act,prop,angle,u
def generate(n,clean=False):
    t=n/FPS;idx=bisect.bisect(ends_sec,t)-1;b=[0]*8;prop2=[0]*6;mu=0
    for k in (idx,idx+1):
        if k<1 or k>=13:continue
        width=min(2.46,g[k]['window']*.364)
        if abs(t-ends_sec[k])<width/2:
            idx=k-1;b,prop2,_,_=state(k,t);mu=smooth(.5+(t-ends_sec[k])/width);break
    a,prop,angle,u=state(idx,t);chapter=[0]*6;bar=[0]*6
    # The lower track strip is persistent. At the short intro and tail it holds
    # the first or last track so the line never vanishes between cues.
    bt=max(0,min(len(T['tracks'])-1,bisect.bisect([q['start']/SR for q in T['tracks']],t)-1))
    track=T['tracks'][bt]
    if not clean:
        active=next((q for q in chapter_cues if q['start']<=t<q['end']),None)
        if active is not None:
            if title_rows.get('file')!=active['file']:
                title_rows['row']=rect(np.asarray(Image.open(active['file'])),active['x'],active['y'],7)
                title_rows['file']=active['file']
            chapter=title_rows['row'][:5]+[smooth((t-active['start'])/active['fi'])*smooth((active['end']-t)/active['fo'])]
        # Morse remains as a low-level, low-passed background sound only. No visual cue, title, number,
        # or lower progress strip is allowed during the tail.
        if track['id'] != 25 and track.get('display',True) is not False:
            cue=next((q for q in bars if q['id']==track['id']),None)
            if cue is not None:
                if bar_rows.get('file')!=cue['file']:
                    bar_rows['row']=rect(np.asarray(Image.open(cue['file'])),cue['x'],cue['y'],6)
                    bar_rows['file']=cue['file']
                bar=bar_rows['row'][:5]+[1.0]
    bar_progress=0.0 if track['id']==25 else max(0.,min(1.,(t-track['start']/SR)/(track['end']/SR-track['start']/SR)))
    response=float(audio_response[min(int(t*BASE_FPS),len(audio_response)-1)])
    if g[idx]['idx']==13 and not chapter[3]:
        z=np.array((16.433,4.900,7.618));x,y=xy(13,z).round().astype(int)
        q=-.35+sum(.65*math.exp(-((t-r)/3.8)**2)*(.79+.11*sin(6*t)) for r in ev['radio'])
        ex,ey=xy(13,z+(0,-.06025*sin(q),.06025*cos(q)))-[x-98,y-98]
        u=np.zeros((144,196,4),'u1');cv.line(u,(98,98),(round(ex),round(ey)),(36,24,14,244),2,cv.LINE_AA)
        chapter=rect(u,x-98,y-98,11)
    fade=smooth((ev['black']-t)/10)
    dll.frame((c.c_float*44)(*a,*b,mu,fade,*chapter,*bar,*prop,*prop2,bar_progress,response))

def split():
    # Timeline metadata is authored at 24fps. Render boundaries are converted
    # from seconds so the same edit can be sampled natively at 60fps.
    total=math.ceil(T['frames']/BASE_FPS*FPS)
    f={0,total}
    for o in cues+bars:f.update([round(o['start']*FPS),math.ceil(o['end']*FPS)])
    keys=sorted(f);s=[];chunk=max(1,round(72*FPS))
    for a,b in zip(keys,keys[1:]):
        card=any(x['start']<(a+b)/(2*FPS)<x['end'] for x in cues+bars)
        for k in range(a,b,chunk):s.append([k,min(k+chunk,b),card])
    return s
def run(p,a,b,clean=False):
    tmp=p.with_suffix('.part');dll.start(str(tmp))
    for n in range(a,b):generate(n,clean)
    dll.finish();tmp.replace(p)
if __name__=='__main__':
    W0=int(sys.argv[1]);init(W0);ext='.hevc' if W0==3840 else '.h264'
    out=S/str(W0);out.mkdir(exist_ok=True)
    jobs=split()
    if len(sys.argv)>2 and sys.argv[2]=='test':
        for tm in map(float,sys.argv[3:]):
            a=round(tm*FPS);p=out/(str(a)+'test'+ext);t=time.time();count=round(3*FPS);run(p,a,a+count);print(tm,count/(time.time()-t),flush=True)
            call('-i',p,'-frames:v',1,'-vf','scale=960:540','-q:v','2',f'qc/test{int(tm)}.jpg')
    else:
        save(f'renders/{W0}.json',jobs)
        version=sha('scripts/show.dll')+sha('scripts/movie.py')+sha('master_timeline.json')+sha('graphics/cues.json')+f':fps{FPS}'
        for clean in ([False]):
            for j,(a,b,card) in enumerate(jobs):
                # Clean pass is a complete reusable picture track, including non-card blocks.
                p=out/(f'{a:06}'+('_clean' if clean else '')+ext);keep=p.with_suffix('.ok')
                if p.exists() and keep.exists() and keep.read_text()==version+':'+sha(p):continue
                if shutil.disk_usage(out).free<1.2e9:raise ValueError('disk headroom')
                t=time.time();run(p,a,b,clean);keep.write_text(version+':'+sha(p))
                print(time.ctime(),j+1,len(jobs),p.stem,b,round((b-a)/(time.time()-t),1),p.stat().st_size,flush=True)






