from base import *
titles=['Olson','evening','Октябрь · Осенняя песнь','Прекрасное далёко','Avril 14th','Первый снег','Я буду жить для тебя','Inside Out','Снег над Ленинградом','Peace Piece','Piano Concerto No. 2 · II. Andante','Sleep','Heavy Water / I’d Rather Be Sleeping','Des pas sur la neige','Pavane pour une infante défunte','Take Me Somewhere Nice','#3','Blossom','I Can Almost See You','Everything You Do Is a Balloon','Samskeyti (Live)','Piano Concerto No. 2 · II. Adagio sostenuto','Ashes in the Snow','An Ending (Ascent)','Сигнал']
artist=['Boards of Canada','corn wave','П. И. Чайковский · 古典钢琴诗','Инструментальная версия','Aphex Twin','Перемотка','Ploho','Duster','Микаэл Таривердиев','Bill Evans','Д. Шостакович · M. Rubackytė · M. Pitrėnas','Slowdive','Grouper','Claude Debussy · Pascal Rogé','Maurice Ravel · Jean-Yves Thibaudet','Mogwai','Aphex Twin','Tartars','Hammock','Boards of Canada','Sigur Rós','С. Рахманинов · 郎朗 · V. Gergiev','MONO','Brian Eno','morse.mp3']
sc=[1,1,5,5,5,12,3,3,10,2,2,4,4,4,6,8,7,11,13,13,9,9,14,14,14]
labels=['','Room','Cafe','Yard','School','Kitchen','Library','Garages','Cinema','Tower','Grocery','BusStop','Landing','Radio','Dawn']
tr=[6,4.7,-1.08,3,-2.05,1.65,3.25,2.65,3,-1.7,-3.1,4.9,4,-2.15,2.85,7.6,7.8,6.9,7.8,4.6,0,-3.2,8.8,-5.6,0]
why='磁带底噪与第二轨前导相接|降下人声尾部给第一粒琴音|琴尾留白，暖气先行|广播收窄，保留键盘|保留最后的键音和空房间|鼓低频先让开|切短双鼓重拍区|雪地的风被玻璃滤掉|远广播向近琴过渡|和弦消失后才进乐团|弦乐完全离开，再听教室|吉他延响接人声|先退持续音，留清楚的琴头|留白给足迹之间的空间|不截断钢琴，卷轴先响|放映机和雪雾接住人声尾韵|铺底交给新音头|室外高频渐收|给电子前奏留空间|末拍完整保留，现场缓入|等演奏自然结束|尊重长尾韵，留三秒风|保留主峰，尾奏交给漂浮和声|消散后只留高空风|完整电码后风声延长'.split('|')
# Values in seconds refer to deliberate bridge only. Remove only verified non-musical digital floor at long tails.
lpf={3:7700,4:5300,5:9800,9:6200,10:10200,14:8300,15:10200}
targets=[-19.3,-17.35,-18.7,-18.25,-19.2,-16.15,-16.25,-17.3,-17.7,-18.5,-18.1,-16.7,-18,-20.3,-19.2,-15.6,-19.2,-17.1,-17.5,-16.3,-17.25,-18.25,-15.25,-18.3,-27]
composers={3:'Pyotr Ilyich Tchaikovsky',9:'Микаэл Таривердиев',11:'Dmitri Shostakovich',14:'Claude Debussy',15:'Maurice Ravel',22:'Sergei Rachmaninoff'}
players={3:'古典钢琴诗（文件署名）',4:'',11:'Mūza Rubackytė / Lithuanian National Chamber Orchestra / Modestas Pitrenas',14:'Pascal Rogé',15:'Jean-Yves Thibaudet',22:'郎朗 / Valery Gergiev / Mariinsky Orchestra'}
full={3:'十月 秋之歌 · Октябрь. Осенняя песнь',4:'Прекрасное далёко · 美好的远方（伴奏）',11:'Piano Concerto No. 2 in F Major, Op. 102: II. Andante',14:'Préludes, Livre I, No. 6 · Des pas sur la neige',17:'#3 (Rhubarb)',22:'Piano Concerto No. 2 in C Minor, Op. 18: II. Adagio sostenuto'}
chap={1:('I','Дом','家'),6:('II','Город','城市'),12:('III','Память','记忆'),17:('IV','Тишина','寂静'),21:('V','Рассвет','黎明')}
source=read('manifest/sources.json')
a=[];tx=[];scenes=[];cards=[];chapters=[]
p=sec(8.1)
for i,x in enumerate(source,1):
    d=x['duration_samples']
    ina=sec(max(0.,x['first']-.65)) if i not in [23,25] else 0
    out=d if i==25 or d/SR-x['last']<2 else min(d,sec(x['last']+1.45))
    l=out-ina;end=p+l;t=p/SR
    k=sc[i-1];j=labels[k];f=labels.index(j)
    dyn=np.load(S/f'dyn{i}.npy')
    b=dyn[(dyn[:,0]>ina/SR)&(dyn[:,0]<out/SR)]
    phrase=float(b[np.argmax(b[:,1]>x['LUFS']-14),0])-ina/SR
    overlap=max(tr[i-1],0);hold=max(-tr[i-1],0)
    curve='air' if tr[i-1]<=0 else 'S' if i in (2,6,7,8,12,13,20,23) else 'power'
    nextp=end-sec(overlap)+sec(hold)
    decision=dict(next=i+1 if i<25 else None,overlap=overlap,gap=hold,curve=curve,note=why[i-1])
    a.append(dict(id=i,source=x['source'],display_title=titles[i-1],full_title=full.get(i,titles[i-1]),artist=artist[i-1],composer=composers.get(i,''),performers=players.get(i,artist[i-1] if i not in composers else ''),duration_samples=l,**{'in':ina,'out':out},start=p,end=end,gain=round(targets[i-1]-x['LUFS'],3),filter_Hz=lpf.get(i,0),LUFS=x['LUFS'],dBTP=x['dBTP'],transition=decision,scene=j,first=x['first']-ina/SR,entry=round(phrase,3),peak=round(x['max_at']-ina/SR,3),release=x['last']-ina/SR))
    if not scenes or scenes[-1]['scene_id']!=j:
        n=len(scenes)
        delta=[0,1.95,-.85,1.08,1.43,1.74,-1.28,-.74,1.83,3.37,3.57,3.31,1.98,0][n]
        cut=round((t+delta)*24) if n else 0
        win=[0,4,3,5,4,4,5,4,6,7,6,5,8,0][n]
        settle=cut/24+win/2
        if scenes:scenes[-1]['end_frame']=cut
        if i in chap:
            ch,ru,zh=chap[i];chapters.append(dict(id=i,roman=ch,ru=ru,zh=zh,stable=settle,start=settle+2,end=settle+12))
        scenes.append(dict(scene_id=j,idx=9 if f==14 else f,chapter=ch,track=i,camera='MAIN',start_frame=cut,offset=delta,window=win,bridge=why[i-2] if i>1 else 'room pre-roll',light_seconds={1:[7,35],5:[15,34],12:[26,41],3:[28,49],10:[46,56],2:[32,57],4:[38,57],6:[13,42],8:[6,39],7:[18,29],11:[28,42],13:[9,38],9:[-6,25],14:[25,58]}[k]))
    if i<25:
        first=max(t+max(phrase,0)+2,settle+(14.1 if i in chap else 1.4))
        cards.append(dict(id=i,start=first,end=first+13,seconds=round(l/SR),scene=j))
    if i<25:tx.append([i,stamp(nextp/SR,True),tr[i-1],curve,why[i-1]])
    p=nextp
frames=math.ceil((end+sec(23))/2000)
scenes[-1]['end_frame']=frames
def at(i,add=0):return a[i-1]['start']/SR+add
events=dict(MONO=[at(23,n) for n in (0,123,208,287,364,463,481,582,666,686)],sunrise=at(23,481),reverse=at(23,464),Eno=at(24),end_music=a[23]['end']/SR,morse=at(25),wind_end=frames/24-2,black=frames/24-3,fade=frames/24-13,cinema=[at(16,x) for x in [0,91,151,208,273,340,404]],radio=[at(19,107),at(20,84),at(20,317)],tower=[at(21),at(22),at(22,275),at(22,445),at(22,679),at(23),at(23,204),at(23,344),at(23,481),at(23,660),at(24)])
for s in scenes:
    t=s['start_frame']/24;z=s['end_frame']/24;duration=z-t
    s.update(space='foley/'+s['scene_id']+'.json',actions=[round(t+duration*j,4) for j in [.18,.493,.719,.873]],titles=[v for v in cards+chapters if t<=v['start']<z],gust_periods=[31.3+s['idx']*.173,59.23+s['idx']*.31])
alltitles=sorted(cards+chapters,key=lambda x:x['start'])
assert all(x['end']<y['start'] for x,y in zip(alltitles,alltitles[1:]))
T=dict(SR=SR,fps=[24,1],samples=frames*2000,frames=frames,tracks=a,scenes=scenes,cards=cards,chapters=chapters,events=events)
save('master_timeline.json',T)
table('manifest/cuts.csv',[['from','next_start','overlap (- gap)','curve','reason']]+tx)
table('manifest/cues.csv',[['id','start','end','location','artist','piece','version','samples','gain_dB','LPF','sha256']]+[[v['id'],stamp(v['start']/SR,True),stamp(v['end']/SR,True),v['scene'],v['artist'],v['full_title'],v['performers'],v['duration_samples'],v['gain'],v['filter_Hz'],source[v['id']-1]['sha256']] for v in a])
table('manifest/scenes.csv',[['location','start','first_frame','end_exclusive','chapter','bridge','window','offset']]+[[v['scene_id'],stamp(v['start_frame']/24,True),v['start_frame'],v['end_frame'],v['chapter'],v['bridge'],v['window'],v['offset']] for v in scenes])
Path('manifest/playlist.m3u8').write_text('#EXTM3U\n'+'\\n'.replace('\\n','\n').join(f"#EXTINF:{x['duration_samples']/SR:.3f},{x['artist']} - {x['full_title']}\n../{x['source']}" for x in a)+'\n',encoding='utf8')
Path('manifest/B站章节.txt').write_text('00:00:00  Дом · 家\n'+'\n'.join(stamp(v['start']/SR)+' '+v['artist']+' — '+v['full_title'] for v in a[:24]),encoding='utf8')
Path('graphics/index.srt').write_text('\n'.join(f"{n}\n{stamp(v['start'],1)} --> {stamp(v['end'],1)}\n"+(v['roman']+'  '+v['ru']+'\n'+v['zh'] if 'ru'in v else a[v['id']-1]['display_title']+'\n'+a[v['id']-1]['artist'])+'\n' for n,v in enumerate(alltitles,1)),encoding='utf8')
print(stamp(frames/24),frames,'sunrise',stamp(events['sunrise']),'morse',stamp(at(25)))

