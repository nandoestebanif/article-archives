"""Figura 7 = (a) arquitecturas comparadas (Fig07a) + (b) modelo A. Figura 8 = (a) grietas + (b) humedad y acero."""
from pathlib import Path
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
A=Path(__file__).parent; S=A/'salida'; W=3898; F=ImageFont.truetype('C:/Windows/Fonts/timesbd.ttf',round(9/72*600))
def tit(t,ind=46): i=Image.new('RGB',(W,118),'white'); ImageDraw.Draw(i).text((ind,8),t,font=F,fill='#000000'); return i
def ap(L,n):
    c=Image.new('RGB',(W,sum(i.height for i in L)),'white'); y=0
    for i in L: c.paste(i,(0,y)); y+=i.height
    c.save(S/n,dpi=(600,600)); print(n,c.size,round(c.height/W*165),'mm')
def recorta(i,m=20):
    a=np.asarray(i.convert('L')); f=np.where((a<250).any(1))[0]; return i.crop((0,max(0,f[0]-m),i.width,min(i.height,f[-1]+m)))
o=lambda n: recorta(Image.open(S/n).convert('RGB'))
ap([tit('(a) Arquitecturas comparadas'),o('Fig07a_comparacion.png'),Image.new('RGB',(W,60),'white'),tit('(b) Modelo A: elementos de la fachada'),o('Arq1_modeloA_elementos.png')],'Fig07_comparacion_y_modeloA.png')
ap([tit('(a) DeepLabV3+: grietas'),o('Arq2_deeplabv3plus_grietas.png'),Image.new('RGB',(W,90),'white'),tit('(b) DINOv2 Base congelado con cabeza de 4 capas: humedad y acero expuesto'),o('Arq3_dinov2_humedad_acero.png')],'Fig08_grietas_humedad_acero.png')
