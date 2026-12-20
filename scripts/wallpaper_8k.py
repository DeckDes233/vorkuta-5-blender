from pathlib import Path
from PIL import Image, ImageEnhance, ImageFilter
import json, hashlib, time

ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT.parent/'zato-ytpmv'/'ZATO-Institute'/'Playlist'/'Winter'/'prints'
OUT=ROOT/'wallpapers_8K'
QC=ROOT/'qc'/'wallpaper'
OUT.mkdir(parents=True,exist_ok=True); QC.mkdir(parents=True,exist_ok=True)

choices=[
 ('01_room_wide','01_Room.jpg','Room / bedroom wide'),
 ('02_room_detail','01_Room_detail.jpg','Room / desk and lamp'),
 ('03_cafe_wide','02_Cafe.jpg','Cafe / empty dining room'),
 ('04_cafe_detail','02_Cafe_detail.jpg','Cafe / table trace'),
 ('05_yard_wide','03_Yard.jpg','Yard / abandoned rocket'),
 ('06_yard_detail','03_Yard_detail.jpg','Yard / rocket close structure'),
 ('07_school_wide','04_School.jpg','School / classroom'),
 ('08_school_detail','04_School_detail.jpg','School / notebook and blackboard'),
 ('09_kitchen_wide','05_Kitchen.jpg','Kitchen / cold window'),
 ('10_kitchen_detail','05_Kitchen_detail.jpg','Kitchen / cup and calendar'),
 ('11_library_wide','06_Library.jpg','Library / reading room'),
 ('12_library_detail','06_Library_detail.jpg','Library / books and lamp'),
 ('13_garages_wide','07_Garages.jpg','Garages / snowed doors'),
 ('14_cinema_wide','08_Cinema.jpg','Cinema / empty screen'),
 ('15_tower_night','09_Tower.jpg','Tower / city at night'),
 ('16_tower_dawn','09_Tower_detail.jpg','Tower / orange dawn'),
 ('17_grocery_wide','10_Grocery.jpg','Grocery / deserted shop'),
 ('18_bus_stop','11_BusStop.jpg','Bus stop / snow and mosaic'),
 ('19_landing','12_Landing.jpg','Landing / stairwell'),
 ('20_radio_room','13_Radio.jpg','Radio room / clock and receiver'),
]

def sha(p):
 h=hashlib.sha256();
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()

manifest=[]
for idx,(stem,src_name,scene) in enumerate(choices,1):
 src=SRC/src_name
 if not src.exists(): raise FileNotFoundError(src)
 im=Image.open(src).convert('RGB')
 if abs(im.width/im.height-16/9)>0.002: raise ValueError(f'{src} has non-16:9 size {im.size}')
 # Native 16:9 source. Upscale for wallpaper output without adding any UI layer.
 im=im.resize((7680,4320),Image.Resampling.LANCZOS)
 im=im.filter(ImageFilter.UnsharpMask(radius=1.15,percent=46,threshold=3))
 # Keep the original cool Soviet palette and only recover a small amount of contrast lost in scaling.
 im=ImageEnhance.Contrast(im).enhance(1.025)
 out=OUT/f'{idx:02d}_{stem}_8K.jpg'
 im.save(out,format='JPEG',quality=96,subsampling=0,optimize=True)
 manifest.append({'index':idx,'file':out.name,'source':str(src),'scene':scene,'width':7680,'height':4320,'format':'JPEG','ui':False,'source_sha256':sha(src),'output_bytes':out.stat().st_size})
print('wallpapers',len(manifest),'total_gb',round(sum(x['output_bytes'] for x in manifest)/1e9,3))
(OUT/'wallpaper_manifest.json').write_text(json.dumps({'created':time.strftime('%Y-%m-%dT%H:%M:%S'),'size':[7680,4320],'count':len(manifest),'ui_policy':'pure image only','items':manifest},ensure_ascii=False,indent=2),encoding='utf-8')
# Contact sheet for review, kept small and separate from deliverables.
thumbs=[]
for x in manifest:
 im=Image.open(OUT/x['file']); im.thumbnail((480,270)); thumbs.append((x['index'],im.copy()))
from PIL import ImageDraw
sheet=Image.new('RGB',(1920,((len(thumbs)+3)//4)*300),(16,16,18)); d=ImageDraw.Draw(sheet)
for i,(num,im) in enumerate(thumbs):
 x=(i%4)*480; y=(i//4)*300; sheet.paste(im,(x,y)); d.text((x+10,y+278),f'{num:02d}',fill='white')
sheet.save(QC/'wallpaper_8k_contact.jpg',quality=92)
print('manifest',OUT/'wallpaper_manifest.json')
print('contact',QC/'wallpaper_8k_contact.jpg')
