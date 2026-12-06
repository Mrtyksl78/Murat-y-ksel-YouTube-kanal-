import sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance
W,H=1280,720
BL="/usr/share/fonts/opentype/inter/InterDisplay-Black.otf"
F=lambda s: ImageFont.truetype(BL,s)
def make(bgpath,out,num,l1,l2,chips):
    src=Image.open(bgpath).convert("RGB")
    sc=max(W/src.width,H/src.height); bg=src.resize((round(src.width*sc),round(src.height*sc)),Image.LANCZOS)
    l=(bg.width-W)//2; t=(bg.height-H)//2; bg=bg.crop((l,t,l+W,t+H))
    bg=ImageEnhance.Contrast(bg).enhance(1.15)
    grad=Image.new("L",(W,H)); g=ImageDraw.Draw(grad)
    for x in range(W): g.line([x,0,x,H],fill=int(max(0,min(235,235-(x-380)*0.45))))
    img=Image.composite(Image.new("RGB",(W,H),(5,5,8)),bg,grad); d=ImageDraw.Draw(img)
    logo=Image.open("../003-bjk-avrupa-geceleri/bjk-arma.png").convert("RGBA"); s=150/logo.height
    logo=logo.resize((round(logo.width*s),150)); img.paste(logo,(W-logo.width-30,24),logo)
    def tx(x,y,s,f,fill): d.text((x,y),s,font=f,fill=fill,stroke_width=7,stroke_fill=(0,0,0))
    d.rounded_rectangle([40,36,40+d.textlength(f"BÖLÜM {num}",font=F(46))+40,106],radius=16,fill=(255,204,0))
    d.text((60,42),f"BÖLÜM {num}",font=F(46),fill=(10,10,10))
    tx(40,130,l1,F(104),(255,255,255)); tx(40,250,l2,F(104),(255,255,255))
    y=430; x=40
    for scr,tm in chips:
        f1,f2=F(48),F(32); w=d.textlength(scr,font=f1)+d.textlength(tm,font=f2)+60
        if x+w>W-40: x=40; y+=92
        d.rounded_rectangle([x,y,x+w,y+76],radius=16,fill=(255,255,255))
        d.text((x+20,y+10),scr,font=f1,fill=(200,0,0)); d.text((x+40+d.textlength(scr,font=f1),y+23),tm,font=f2,fill=(10,10,10))
        x+=w+16
    d.text((40,H-60),"BEŞİKTAŞ'IN AVRUPA ZAFERLERİ",font=F(34),fill=(255,204,0),stroke_width=4,stroke_fill=(0,0,0))
    img.save(out,quality=92)
make("kapak-kare/barcelona_96.jpg","bolum-1/kucuk-resim-1280x720.jpg",1,"İNÖNÜ'NÜN","DEV GECELERİ",[("3-1","PSG"),("3-0","BARCELONA"),("2-1","LIVERPOOL")])
make("kapak-kare/manutd_18.jpg","bolum-2/kucuk-resim-1280x720.jpg",2,"İNGİLTERE'DE","İKİ ZAFER",[("0-2","CHELSEA"),("0-1","MAN UTD")])
make("kapak-kare/porto_51.jpg","bolum-3/kucuk-resim-1280x720.jpg",3,"YENİLMEZ","GRUP 2017-18",[("14","PUAN"),("6","MAÇ"),("0","YENİLGİ")])
