"""Figura del vuelo: (a) posiciones de cámara y solape del primer vuelo, (b) ortomosaico (informe de Metashape incluido en la memoria
descriptiva del dron). Sin nombre del asentamiento ni coordenadas."""
from pathlib import Path
import io, fitz
from PIL import Image, ImageDraw, ImageFont
B = Path(r'E:\Projects\deep learning\SOCIS')
d = fitz.open(B / 'PDF EVALUACION/MEMORIA DESCRIPTIVA - DRONE - LAS COLINAS.pdf')
im = lambda x: Image.open(io.BytesIO(d.extract_image(x)['image'])).convert('RGB')
o, p = im(195), im(199)
ko, kp = o.width / 700, p.width / 700
orto = o.crop(tuple(int(v * ko) for v in (108, 195, 572, 825)))
plan = p.crop(tuple(int(v * kp) for v in (40, 28, 580, 572)))
H = 1500
a = plan.resize((round(plan.width * H / plan.height), H), Image.LANCZOS); b = orto.resize((round(orto.width * H / orto.height), H), Image.LANCZOS)
g = 90; c = Image.new('RGB', (a.width + g + b.width, H + 70), 'white'); c.paste(a, (0, 70)); c.paste(b, (a.width + g, 70))
t = ImageDraw.Draw(c); f = ImageFont.truetype(r'C:\Windows\Fonts\arialbd.ttf', 58)
t.text((0, 0), '(a)', font=f, fill='black'); t.text((a.width + g, 0), '(b)', font=f, fill='black')
c.save(B / 'Paper/figuras/finales_hd/Fig_vuelo.png'); print(c.size)
