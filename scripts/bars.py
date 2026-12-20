from base import *
from PIL import Image,ImageDraw,ImageFont

tracks=T=read('master_timeline.json')['tracks']
font=Path('graphics/fonts/ptserif_PT_Serif-Web-Regular.ttf')
cn=Path('C:/Windows/Fonts/NotoSerifSC-VF.ttf')
def ft(n,s=False): return ImageFont.truetype(str(cn if s else font),n)
def draw_mixed(d,x,y,text,size,fill,spacing=0):
    for ch in text:
        f=ft(size,ord(ch)>0x2e00);d.text((x,y),ch,font=f,fill=fill,anchor='ls');x+=f.getlength(ch)+spacing
    return x
def main():
    out=Path('graphics/bars');out.mkdir(exist_ok=True)
    rows=[]
    for sequence,t in enumerate(tracks,1):
        # The Morse tail remains audio-only. It must never create a lower-third bar.
        if t['id']==25 or t.get('display',True) is False:
            continue
        name=f"{t['display_title']}" or t['full_title']
        artist=t.get('artist') or t.get('performers') or ''
        im=Image.new('RGBA',(3000,132),(0,0,0,0));d=ImageDraw.Draw(im)
        d.rounded_rectangle((0,8,2999,128),radius=18,fill=(8,12,16,142),outline=(222,213,196,52),width=2)
        d.line((82,110,2918,110),fill=(228,221,208,126),width=3)
        d.ellipse((82,105,92,115),fill=(186,67,43,225))
        # The source id stays stable for manifests and cue lookup. The on-screen
        # number follows playback order, so a reordered playlist reads 01..25.
        d.text((122,62),f"{sequence:02d}",font=ft(38),anchor='lm',fill=(188,70,47,245))
        if name:
            draw_mixed(d,250,61,name,56,(245,238,222,246),.4)
            if artist:
                draw_mixed(d,252,99,artist,34,(210,207,197,228),.1)
        elif artist:
            draw_mixed(d,250,76,artist,42,(225,220,208,238),.1)
        file=f'graphics/bars/{t["id"]:02d}.png';im.save(file)
        rows.append(dict(id=t['id'],file=file,start=t['start']/SR+1.2,end=t['end']/SR-1.8,x=420,y=1940,w=3000,h=132,fi=1.2,fo=1.8))
    save('graphics/bars.json',rows)
    print('bars',len(rows),time.ctime())
if __name__=='__main__':main()
