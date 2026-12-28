from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
root=Path("assets");root.mkdir(exist_ok=True)
navy="#142B48"; blue="#2676DC"; cyan="#58D9EF"; white="#FFFFFF"
def logo(size):
    im=Image.new("RGBA",(1024,1024),(0,0,0,0));d=ImageDraw.Draw(im)
    d.rounded_rectangle((52,52,972,972),radius=220,fill=navy)
    d.rounded_rectangle((200,200,824,824),radius=132,fill=blue)
    d.line([(512,290),(512,599)],fill=white,width=100)
    d.line([(350,464),(512,626),(674,464)],fill=white,width=100,joint="curve")
    d.rounded_rectangle((326,696,698,748),radius=26,fill=cyan)
    return im.resize((size,size),Image.Resampling.LANCZOS)
logo(256).save(root/"logo.png")
logo(256).save(root/"fetchflow.ico",sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
fontpath=Path(r"C:\Windows\Fonts\segoeuib.ttf")
regular=Path(r"C:\Windows\Fonts\segoeui.ttf")
def font(size,bold=False):return ImageFont.truetype(str(fontpath if bold else regular),size)
def splash():
    im=Image.new("RGB",(660,350),navy);d=ImageDraw.Draw(im)
    icon=logo(120);im.paste(icon,(54,58),icon)
    d.text((196,82),"FetchFlow",font=font(45,True),fill=white)
    d.text((198,144),"Download manager",font=font(20),fill="#AFC8E8")
    d.rounded_rectangle((56,240,603,248),radius=4,fill="#294565")
    d.rounded_rectangle((56,240,220,248),radius=4,fill=cyan)
    d.text((56,282),"Starting FetchFlow…",font=font(17),fill=white)
    d.text((56,311),"Developed by Muhammad Taha",font=font(15),fill="#AFC8E8")
    im.save(root/"splash.png")
splash()
for folder in ("browser-extension","firefox-extension"):
    path=Path(folder)/"icons";path.mkdir(exist_ok=True)
    for size in (16,32,48,128):logo(size).save(path/f"icon{size}.png")
im=Image.new("RGB",(164,314),navy);d=ImageDraw.Draw(im);icon=logo(132);im.paste(icon,(16,28),icon);d.text((13,180),"FetchFlow",font=font(23,True),fill=white);d.text((13,215),"Download manager",font=font(12),fill="#AFC8E8");d.text((13,276),"Muhammad Taha",font=font(13),fill=cyan);im.save(root/"wizard.bmp")
im=Image.new("RGB",(55,55),navy);icon=logo(55);im.paste(icon,(0,0),icon);im.save(root/"wizard-small.bmp")
