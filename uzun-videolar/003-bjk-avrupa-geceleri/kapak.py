from PIL import Image, ImageDraw, ImageFont, ImageFilter
W,H=1280,720
BL="/usr/share/fonts/opentype/inter/InterDisplay-Black.otf"
F=lambda s: ImageFont.truetype(BL,s)
img=Image.new("RGB",(W,H),(8,8,10)); d=ImageDraw.Draw(img)
# stadyum ışığı efekti
glow=Image.new("L",(W,H),0); g=ImageDraw.Draw(glow)
g.ellipse([700,-300,1500,500],fill=150); g.ellipse([-300,350,500,1100],fill=60)
glow=glow.filter(ImageFilter.GaussianBlur(120))
img=Image.composite(Image.new("RGB",(W,H),(70,70,80)),img,glow); d=ImageDraw.Draw(img)
for i in range(0,W,80): d.line([i,H,i+300,0],fill=(18,18,22),width=30)
logo=Image.open("bjk-arma.png").convert("RGBA"); s=520/logo.height
logo=logo.resize((round(logo.width*s),520),Image.LANCZOS)
img.paste(logo,(W-logo.width-50,(H-520)//2+20),logo); d=ImageDraw.Draw(img)
def t(x,y,txt,f,fill,st=8): d.text((x,y),txt,font=f,fill=fill,stroke_width=st,stroke_fill=(0,0,0))
t(50,40,"AVRUPA'YI",F(118),(255,255,255))
t(50,175,"TİTRETTİ",F(118),(255,255,255))
d.rounded_rectangle([50,330,50+d.textlength("9 GECE",font=F(88))+60,440],radius=22,fill=(255,204,0))
d.text((80,335),"9 GECE",font=F(88),fill=(10,10,10))
chips=[("3-0","BARCELONA"),("0-1","MAN UTD"),("0-3 → 3-3","BENFICA")]
y=480
x=50
for sc,tm in chips:
    f1,f2=F(46),F(30)
    w=d.textlength(sc,font=f1)+d.textlength(tm,font=f2)+60
    if x+w>W-560+120 and x>50: x=50; y+=90
    d.rounded_rectangle([x,y,x+w,y+74],radius=16,fill=(255,255,255))
    d.text((x+20,y+10),sc,font=f1,fill=(200,0,0))
    d.text((x+40+d.textlength(sc,font=f1),y+22),tm,font=f2,fill=(10,10,10))
    x+=w+16
img.save("kucuk-resim-1280x720.jpg",quality=92)
