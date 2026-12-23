"""Fig. 2 (ubicación) y figura nueva de topografía + geología, compuestas con los píxeles ORIGINALES de los planos U-01, T-01 y
G-01 (sin reescalar el mapa principal). Sin coordenadas del marco, sin cajetín ni nombres. Salida: ../finales_hd/. Todo local."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
Image.MAX_IMAGE_PIXELS = None
B = Path(r'E:\Projects\deep learning\SOCIS')
P = B / 'Data/Ubicacion_BCH_entrega/MAPAS - PNG'
OUT = B / 'Paper/figuras/finales_hd'
F = lambda n, b=True: ImageFont.truetype(r'C:\Windows\Fonts\arialbd.ttf' if b else r'C:\Windows\Fonts\arial.ttf', n)


def abrir(n): return Image.open(P / n).convert('RGB')


def rotulo(im, texto, tam, x=0, y=0):
    d = ImageDraw.Draw(im); f = F(tam); c = d.textbbox((0, 0), texto, font=f); m = tam // 3
    d.rectangle([x, y, x + c[2] + 2 * m, y + c[3] + 2 * m], fill='white'); d.text((x + m, y + m), texto, font=f, fill='black')


# ---- ubicación: 4 recuadros (2 × 2) arriba y el mapa principal abajo
u = abrir('U-01 UBICACION LOCALIZACION A2 BCH.png')
main = u.crop(tuple(v * 6 for v in (49, 62, 786, 631)))
W = main.width; g = 36; wi = (W - g) // 2
ins = []
for caja, t in (((810, 46, 1138, 181), 'Perú'), ((810, 201, 1138, 346), 'Departamento de Lima'), ((810, 367, 1138, 498), 'Provincia de Lima'),
                ((810, 514, 1138, 646), 'Distrito de Lurigancho')):
    a = u.crop(tuple(v * 6 for v in caja)); a = a.resize((wi, round(a.height * wi / a.width)), Image.LANCZOS)
    rotulo(a, t, 92); ins.append(a)
h1, h2 = max(ins[0].height, ins[1].height), max(ins[2].height, ins[3].height)
c = Image.new('RGB', (W, h1 + h2 + main.height + 2 * g), 'white')
for k, a in enumerate(ins): c.paste(a, ((wi + g) * (k % 2), 0 if k < 2 else h1 + g))
c.paste(main, (0, h1 + h2 + 2 * g)); c.save(OUT / 'Fig02_ubicacion.png'); print('fig2', c.size)

# ---- topografía (a) y geología (b)
T = abrir('T-01 PLANO TOPOGRAFICO A1 BCH.png'); G = abrir('G-01 geologico A1 BCH.png')
k = T.height / 1400
a = T.crop(tuple(round(v * k) for v in (43, 57, 945, 908)))
b = G.crop(tuple(round(v * k) for v in (43, 57, 570, 749)))
H = 4200
a = a.resize((round(a.width * H / a.height), H), Image.LANCZOS); b = b.resize((round(b.width * H / b.height), H), Image.LANCZOS)
g = 60; W = a.width + g + b.width; alto_ley = 330
c = Image.new('RGB', (W, H + alto_ley), 'white'); c.paste(a, (0, 0)); c.paste(b, (a.width + g, 0))
rotulo(c, '(a)', 150, 0, 0); rotulo(c, '(b)', 150, a.width + g, 0)
d = ImageDraw.Draw(c)


def muestra(x, y, color, texto):
    d.rectangle([x, y, x + 120, y + 80], fill=color, outline='black', width=4); d.text((x + 150, y - 4), texto, font=F(88, False), fill='black')
    return x + 150 + d.textlength(texto, font=F(88, False)) + 90


def color_de(x, y): return G.getpixel((round(x * k), round(y * k)))


y = H + 60
d.line([40, y + 40, 190, y + 40], fill=(140, 60, 30), width=14); d.text((220, y - 4), 'curvas de nivel (cada 1 m; mayores cada 5 m)', font=F(88, False), fill='black')
x = a.width + g
# colores tomados de la columna estratigráfica del propio plano (posiciones en la miniatura de 989 × 1400)
x = muestra(x, y - 5, color_de(764, 118), 'aluvial'); x = muestra(x, y - 5, color_de(776, 161), 'volcánico'); muestra(x, y - 5, color_de(776, 199), 'intrusivo')
y += 140
d.line([40, y + 40, 190, y + 40], fill=(200, 20, 20), width=14); d.text((220, y - 4), 'límite del área de estudio y secciones', font=F(88, False), fill='black')
c.save(OUT / 'Fig_topo_geo.png'); print('topo_geo', c.size, [color_de(764, 118), color_de(776, 161), color_de(776, 199)])
