import sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont
L="/tmp/claude-0/-home-user-Murat-y-ksel-YouTube-kanal-/31e50ff2-16e8-5542-bd1f-26bf9c61ecff/scratchpad/logos/"
F="/usr/share/fonts/opentype/inter/InterDisplay-Black.otf"
W,H=1080,1920
def make(top,bot,tname,bname,tcol,bcol,out,date):
    bg=Image.new("RGB",(W,H))
    d=ImageDraw.Draw(bg)
    for y in range(H):  # club colour gradient top -> bottom
        t=y/H; c=tuple(int(tcol[i]*(1-t)+bcol[i]*t) for i in range(3))
        d.line([(0,y),(W,y)],fill=c)
    # pitch stripes overlay
    st=Image.new("RGBA",(W,H),(0,0,0,0)); sd=ImageDraw.Draw(st)
    for i in range(0,H,160): sd.rectangle([0,i,W,i+80],fill=(255,255,255,18))
    sd.ellipse([W/2-300,H/2-300,W/2+300,H/2+300],outline=(255,255,255,60),width=8)
    sd.line([0,H/2,W,H/2],fill=(255,255,255,60),width=8)
    bg=Image.alpha_composite(bg.convert("RGBA"),st).filter(ImageFilter.GaussianBlur(6))
    bg=Image.alpha_composite(bg,Image.new("RGBA",(W,H),(0,0,0,90)))
    def paste(fn,cy,maxh):
        im=Image.open(L+fn).convert("RGBA")
        s=min(560/im.width,maxh/im.height); im=im.resize((int(im.width*s),int(im.height*s)),Image.LANCZOS)
        sh=Image.new("RGBA",im.size,(0,0,0,0)); sh.putalpha(im.split()[3].point(lambda a:int(a*0.6)))
        sh=sh.filter(ImageFilter.GaussianBlur(18))
        x=(W-im.width)//2; y=cy-im.height//2
        bg.alpha_composite(sh,(x+10,y+16)); bg.alpha_composite(im,(x,y))
    paste(top,450,470); paste(bot,1370,470)
    d=ImageDraw.Draw(bg)
    def txt(s,y,size,fill=(255,255,255)):
        f=ImageFont.truetype(F,size)
        while d.textlength(s,font=f)>W-80: size-=4; f=ImageFont.truetype(F,size)
        x=(W-d.textlength(s,font=f))/2
        d.text((x+6,y+8),s,font=f,fill=(120,120,120),stroke_width=7,stroke_fill=(120,120,120))
        d.text((x,y),s,font=f,fill=fill,stroke_width=7,stroke_fill=(0,0,0))
    txt(tname,705,96); txt(bname,1630,96)
    # VS in turquoise transparent circle
    ov=Image.new("RGBA",(W,H),(0,0,0,0)); od=ImageDraw.Draw(ov)
    od.ellipse([W/2-115,H/2-105,W/2+115,H/2+125],fill=(0,220,205,140),outline=(0,0,0),width=6)
    bg.alpha_composite(ov); d=ImageDraw.Draw(bg)
    txt("VS",H//2-65,130)
    txt("MAÇ ÖNÜ ANALİZ",70,70)
    txt(date,1800,52,fill=(0,235,220))
    bg.convert("RGB").save(out,quality=92)
a=sys.argv
make("bjk.png","sam.png","BEŞİKTAŞ","SAMSUNSPOR",(20,20,20),(200,16,46),a[1],"6 ARALIK • 16:00")
make("ts.png","cor.png","TRABZONSPOR","ÇORUM FK",(110,25,45),(150,0,20),a[2],"6 ARALIK • 19:00")
