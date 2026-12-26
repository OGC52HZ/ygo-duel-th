#!/usr/bin/env python3
# SPDX-License-Identifier: CC0-1.0
"""Generate original neutral fallback art. No input images/fonts/music or third-party assets."""
import argparse,pathlib
from PIL import Image,ImageDraw
p=argparse.ArgumentParser();p.add_argument("out",type=pathlib.Path);a=p.parse_args()
a.out.mkdir(parents=True,exist_ok=True)
glyphs={
"D":["11110","10001","10001","10001","10001","10001","11110"],
"M":["10001","11011","10101","10101","10001","10001","10001"],
"G":["01110","10001","10000","10111","10001","10001","01110"],
"T":["11111","00100","00100","00100","00100","00100","00100"],
"X":["10001","10001","01010","00100","01010","10001","10001"],
"N":["10001","11001","10101","10011","10001","10001","10001"],
"O":["01110","10001","10001","10001","10001","10001","01110"],
"I":["11111","00100","00100","00100","00100","00100","11111"],
"A":["01110","10001","10001","11111","10001","10001","10001"],
"E":["11111","10000","10000","11110","10000","10000","11111"],
" ":"00000 "*7,
}
def write(d,label,y,scale,color):
    width=(len(label)*6-1)*scale; x=(177-width)//2
    for ch in label:
        rows=glyphs[ch] if ch!=" " else ["00000"]*7
        for i,row in enumerate(rows):
            for j,bit in enumerate(row):
                if bit=="1":d.rectangle((x+j*scale,y+i*scale,x+(j+1)*scale-1,y+(i+1)*scale-1),fill=color)
        x+=6*scale
themes={"classic":("#182631","#B6C8CB","#415C68"),"neon-tech":("#102529","#55E7CE","#285E62"),"solar-metal":("#382720","#F2B26D","#73533F")}
for name,(bg,fg,subtle) in themes.items():
    im=Image.new("RGB",(177,254),bg);d=ImageDraw.Draw(im)
    d.rounded_rectangle((10,10,166,243),12,outline=subtle,width=2)
    d.line((26,38,151,38),fill=subtle,width=2);d.line((26,213,151,213),fill=subtle,width=2)
    # An original abstract arrangement, intentionally not a franchise card back/picture.
    for x,y in ((57,62),(88,62),(119,62),(57,93),(88,93),(119,93)):
        d.rounded_rectangle((x-8,y-8,x+8,y+8),4,outline=subtle,width=2)
    d.rounded_rectangle((80,85,96,101),4,fill=fg)
    write(d,"GTO",120,5,fg);write(d,"NO IMAGE",171,2,fg)
    im.save(a.out/(name+"-unknown.jpg"),"JPEG",quality=95,subsampling=0,optimize=False)
print("3 original neutral placeholder themes generated, 177x254; no protected assets used")
