from music import *
from scipy.signal import resample_poly
from math import tau
scenes=T['scenes'];E=T['events'];sr=12000
names=['space','weather','mechanics','objects','wireless']
# material / device / pan / incidental sound / position / wind centre / distance / decay / floor / wind / machine
spec=[
('棉布·木墙','灯丝',-.11,'轻纱',-.38,-.13,3.8,.35,-50,-52,-60),
('白釉·壁砖','暖气管',-.54,'壶身回缩',.27,-.48,3.2,.47,-48,-51,-52),
('水磨石','暖气',-.62,'热胀冷缩',-.42,-.36,3.1,1.16,-48,-48,-50),
('屋间空地','圆窗风鸣',-.16,'薄板与雪',.22,-.18,5.3,.59,-54,-39,-53),
('货架·厚玻璃','冷柜',-.51,'冷柜壳体',-.57,.01,3.7,.39,-50,-52,-47),
('软垫·木桌','风道',.15,'冰中细裂',-.08,-.57,1.72,.29,-50,-51,-59),
('木课桌·粉墙','日光灯',.04,'窗纱',-.62,-.59,4.7,.67,-51,-53,-55),
('厚纸木格','镇流器',-.08,'书架收缩',.53,-.59,3.9,.23,-53,-56,-61),
('天鹅绒座椅','放映机',-.06,'片门',-.08,.04,5.83,.62,-50,-69,-46),
('车库金属','缆线',-.58,'铁皮微颤',.48,-.24,4.8,.38,-57,-43,-54),
('站台·马赛克','灯管',-.59,'檐雪',-.31,.34,4.1,.31,-53,-42,-53),
('木板·橡胶','变压器',-.43,'热金属',-.26,.05,2.7,.42,-51,-57,-50),
('高空','钢架',.36,'栏杆余振',.54,.08,1.76,.19,-56,-45,-61),
('高空','钢架',.36,'栏杆余振',.54,.08,1.76,.19,-56,-45,-61)]
markers=[]
def amp(l):return 10**(l/20)
def pan(p):return np.array([(1-p)**.5,(1+p)**.5],dtype='f4')
def world(j,p,dist,dy=0,back=False):
    m=read(f"manifest/optics{scenes[j]['idx']}.json")
    v=np.array([p,dy,(1 if back else -1)*np.sqrt(1-p*p-dy*dy)])
    return list(np.round((np.array(m['world'])@np.r_[v*dist,1])[:3],4))
def norm(x):return x/max(1e-8,np.sqrt(np.mean(x*x)))
class Bus:
    def __init__(self,j):
        self.j=j;sc=self.sc=scenes[j];self.i=i=sc['idx']
        mat,unit,mp,obj,op,wp,dist,decay,room,wind,mech=spec[j]
        seed=88439+i
        self.rng=np.random.default_rng(seed);self.filters={};self.ev=[]
        self.outside=i in [3,7,9,11]
        self.srcs={}
        self.start=round(sc['start_frame']/24*sr);self.end=round(sc['end_frame']/24*sr)
        self.pre=[0,4,4,5,4,4,4,4,6,7,6,5,8,0][j]*sr
        self.post=[3,3,4,3,3,4,3,5,5,4,3,6,0,0][j]*sr
        self.origin=self.start if j!=13 else round(scenes[12]['start_frame']/24*sr)
        def source(n,p,r,why,h=0,rear=False):
            self.srcs[n]=dict(xyz=world(j,p,r,h,rear),distance=r,pan=p,trigger=why)
        source(unit,mp,dist,'周期 / 机械底声',.43 if i==8 else -.05,i==8)
        source(obj,op,dist,'阵风或热收缩',.15)
        source('air',wp,dist+4,'画面同相的风场')
        if i in [4,13]:source('clock',.52,dist+1.5,'每秒，减弱高频',.19)
        if i==13:source('receiver',.02,2.42,'接收');source('speaker',.32,2.64,'静噪开关')
        if i==5:source('speaker',.43,3.75,'第四首前奏',.35)
        if j==13:source('memory',.27,1.95,'尾声一次')
        acts=sc['actions']
        for k,t in enumerate(acts):
            if (i in [6,11,5,2] and k!=1) or (i in [12,10] and k!=2) or (i==9 and (j==13 or k%2)) or (i==13 and k!=3):continue
            if i in [1,3,4,7,11]:
                a=np.linspace(t-9,t+9,121);t=float(a[self.gust(a-self.origin/sr).argmax()])+.31
            self.event(t,op,decay,k)
        self.bed=None;bed='';at=0
        if i not in [10,13,9,8,2,11]:
            p=next((P/('motion/mix' if i<=9 else 'finish/stems')).glob(f'{i:02}_*.flac'))
            x,fs=sf.read(p,dtype='float32',frames=48000*48)
            self.bed=norm(resample_poly(x,sr,fs,axis=0).astype('f4'))
            bed=str(p.relative_to(R.parent));self.at=at=round((sc['start_frame']/24+24.4)*sr)
        save(sc['space'],dict(scene=sc['scene_id'],material=mat,listener=world(j,0,0),rt60=decay,occlusion='open' if self.outside else 'wall / glass LP',sources=self.srcs,seed=seed,
          used_previous_bed=bed,bed_entry_s=at/sr,events=[a/sr for a,_ in self.ev],pre_s=self.pre/sr,post_s=self.post/sr,
          **dict(start_sample=self.start*4,end_sample=self.end*4,**{'source_type':'acoustic centres estimated in camera basis'}),wind_periods=sc['gust_periods'],levels_dbFS=[room,wind,mech]))
    def gust(self,t):
        a,b=self.sc['gust_periods']
        return .36*np.sin(tau*t/a)+.26*np.sin(tau*t/b)+.18*np.sin(t*.09545)+.19*np.sin(t*.043)
    def event(self,t,p,decay,k):
        rng=self.rng;i=self.i;u=np.arange(sr*3)/sr
        if i in [1,4,11] or (i==3 and k%2):
            x=sosfilt(butter(2,[390,2600],fs=sr,btype='bandpass',output='sos'),rng.standard_normal(len(u)))
            x*=u**1.5*np.exp(-u*rng.uniform(3.5,6.1))*(1+.26*np.sin(29*u)+.17*np.sin(40*u))
        else:
            freq={3:194,6:313,8:636,2:1134,5:704,7:150,9:235,12:301}.get(i,401)*rng.uniform(.82,1.17)
            x=sum(np.sin(tau*freq*r*u)*np.exp(-u*(a+1.85*r))/r for r,a in [(1,5),(1.45,9),(2.93,16),(4.09,20)])
            x*=1-np.exp(-u*142)
        x=x/(1e-7+np.max(abs(x)))*amp(rng.uniform(-45,-37) if i not in [6,2,9] else -45)
        y=x[:,None]*pan(p+rng.uniform(-.08,.08))
        for d in [.009,.017,.024,.037,*rng.uniform(.046,decay,37)]:
            delay=round(sr*d);y[delay:]+=x[:-delay,None]*pan(rng.uniform(-.8,.8))*.17*np.exp(-6.9*d/decay)
        self.ev.append((round(t*sr),y.astype('f4')))
        markers.append([stamp(t,True),self.sc['scene_id'],spec[self.j][3],round(t,4),p,round(db(abs(y).max()),2)])
    def noise(self,key,n,lo,hi,ch=1):
        if key not in self.filters:
            co=butter(2,[lo,hi],fs=sr,btype='bandpass',output='sos')
            v=np.zeros(sr*2);v[0]=1;g=(np.sum(sosfilt(co,v)**2))**-.5
            self.filters[key]=[co.astype('f4'),np.zeros((len(co),2,ch),'f4'),g]
        co,zi,g=self.filters[key]
        x,self.filters[key][1]=sosfilt(co,self.rng.standard_normal((n,ch),dtype='f4'),axis=0,zi=zi)
        return x*np.float32(g)
    def render(self,a,b,buf):
        i=self.i;j=self.j
        mat,unit,mp,obj,op,wp,dist,decay,room,wind,mech=spec[j]
        x=max(a,self.start-self.pre);y=min(b,self.end+self.post)
        if x>=y:return
        n=y-x;tm=np.arange(x,y)/sr;t=tm-self.origin/sr
        w=sm((tm-(self.start-self.pre)/sr)/(self.pre/sr+.01)) if self.pre else np.ones(n)
        if self.post:w*=sm(((self.end+self.post)/sr-tm)/(self.post/sr+.001))
        if j==0:w*=sm(tm/1.95)
        if i==9:w*=sm((E['wind_end']-tm)/10)
        w=np.sqrt(w).astype('f4')[:,None];sl=slice(x-a,y-a)
        def put(k,z):buf[k,sl]+=w*z
        air=.81*self.noise(0,n,85+i*2,393+i*17)+.39*self.noise(1,n,170,1460+i*32,2)
        air*=amp(room)
        if self.bed is not None:
            lo=max(x,self.at);hi=min(y,self.at+len(self.bed))
            if hi>lo:
                dt=np.arange(lo-self.at,hi-self.at)/sr
                air[lo-x:hi-x]+=self.bed[lo-self.at:hi-self.at]*(sm(dt/9)*sm((len(self.bed)/sr-dt)/11))[:,None]*amp(room-5)
        put(0,air)
        g=self.gust(t).astype('f4')[:,None]
        out=self.outside
        haze=(.78*self.noise(2,n,105 if i==9 else 63,294 if out else 173)*pan(wp*.66)+(.51 if out else .24)*self.noise(3,n,209,1310 if out else 504,2))
        haze=haze*(.87+.52*g)+self.noise(4,n,640,2770 if out else 1090,2)*(.15 if out else .037)*(.63+g)**2
        if i==9:haze*=1+.92*sm((tm-E['end_music']+12)/12)[:,None]
        put(1,haze*amp(wind))
        f0={1:100,5:108,12:78,3:263,10:53,2:115,4:100,6:96,8:48,7:220,11:100,13:50,9:131}[i]
        tone=np.sin(t*tau*f0+.52*np.sin(t*.46))+.32*np.sin(t*tau*f0*2.003)
        hum=self.noise(5,n,max(39,f0-38),f0+64)[:,0]
        if i in [5,12,2,1,6]:tone=tone*.22+.86*hum
        elif out:tone=(.23*tone+.79*hum)*(.55+g[:,0])**2
        else:tone=.65*tone+.57*hum
        if i==8:
            phase=(t*24+.011*np.sin(.47*t))%1;gate=np.exp(-phase*12)
            tone=tone*.63+gate*(self.noise(6,n,370,2570)[:,0]*1.4+np.sin(t*tau*485))
        machine=(tone*(1+.11*np.sin(t*.53)+.052*np.sin(t*.074)))[:,None]*amp(mech)*pan(mp)
        if i in [4,13]:
            dt=t%1;tick=np.sin(1493*dt)*np.exp(-dt*58)*(1-np.exp(-350*dt))
            machine+=tick[:,None]*pan(.52)*amp(-56)
        put(2,machine)
        for z,q in self.ev:
            lo=max(z,x);hi=min(z+len(q),y)
            if hi>lo:buf[3,lo-a:hi-a]+=q[lo-z:hi-z]
        if i==13:
            rf=sum(np.exp(-((tm-r)/3.8)**2) for r in E['radio'])
            put(4,self.noise(7,n,407,3320)*(.055+rf[:,None])*.0036*pan(.32))
        elif i in (5,10):
            dt=tm-tr[3 if i==5 else 8]['start']/SR
            put(4,self.noise(7,n,331,3640)*(sm((dt+3)/2)*sm((17-dt)/9))[:,None]*.0014*pan(.43 if i==5 else -.13))
def build():
    buses=[Bus(j) for j in range(14)]
    table('foley/events.csv',[['time','space','object','s','pan','peak'],*markers])
    files=[sf.SoundFile('foley/'+k+'.flac','w',SR,2,subtype='PCM_24',compression_level=.21) for k in names]
    env=mm('env','w+')
    pre=np.zeros((5,64,2),'f4');left=None
    raw=src(25).mean(axis=1);mo=tr[-1]['start']
    signal=raw[:,None]*pan(.27)*amp(tr[-1]['gain'])
    for dt,p in [(.011,.14),(.029,.093),(.061,.051)]:
        k=sec(dt);signal[k:]+=raw[:-k,None]*pan(-.06)*amp(tr[-1]['gain'])*p
    for a in range(0,N//4,8*sr):
        b=min(N//4,a+8*sr)
        cur=np.zeros((5,b-a,2),'f4')
        for bus in buses:bus.render(a,b,cur)
        if left is None:left=cur;continue
        def write(x,left,right):
            full=np.concatenate([pre,left,right],axis=1)
            y=resample_poly(full,4,1,axis=1)[ :,256:256+len(left[0])*4]
            u=max(mo,x);v=min(mo+len(signal),x+y.shape[1])
            if v>u:y[4,u-x:v-x]+=signal[u-mo:v-mo]
            env[x:x+y.shape[1]]=np.sum(y,axis=0)
            for f,data in zip(files,y):f.write(data)
        write((a-left.shape[1])*4,left,cur[:,:64])
        pre=left[:,-64:].copy();left=cur
        if a%(80*sr)==0:print(a/sr,time.ctime(),flush=True)
    write(N-left.shape[1]*4,left,np.zeros_like(pre))
    for f in files:f.close()
    env.flush();print('done',time.ctime(),flush=True)
    encode('env','proxies/A2.m4a','volume=-6dB')
if __name__=='__main__':build()
