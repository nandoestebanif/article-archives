"""Inpainting de patologías con Stable Diffusion 1.5 (datos sintéticos para la Etapa 2).

Sobre fotos REALES de fachadas, usa las máscaras de elementos para decidir DÓNDE puede haber cada patología:
  - humedad (capilaridad): franja irregular en la BASE de un paño de muro (de 8 a 25 % de su alto)
  - acero_expuesto: mancha alargada DENTRO de una columna o viga (recubrimiento roto con varilla oxidada)
La IA pinta solo dentro de esa zona; el resto de la foto queda igual. La máscara de la patología sale sola.

Salida por imagen: <nombre>.jpg (foto con la patología pintada), <nombre>_pat.png (0 fondo, 1 humedad, 2 acero_expuesto)
Uso:  python inpainting_patologias.py <carpeta con img/ y mask/> <carpeta salida> <n por clase> [semilla]
IMPORTANTE para entrenar: generar SOLO con fotos de entrenamiento de cada partición.
"""
import sys, random, json, time
from pathlib import Path
import numpy as np, cv2, torch
from PIL import Image
from diffusers import StableDiffusionInpaintPipeline

MURO, COLUMNA, BANDA = 1, 3, 4
HUMEDAD, ACERO = 1, 2
PROMPTS = {
    HUMEDAD: ['large dark rising damp stain at the base of a wall, dark wet patch with white salt efflorescence, peeling paint, realistic photo',
              'moisture damage at the bottom of a brick wall, dark damp stain and white efflorescence, realistic photo',
              'wet stain at the foot of a plastered wall, discolored, flaking plaster, salt deposits, realistic photo'],
    ACERO: ['exposed corroded steel rebar in broken concrete column, rusty reinforcement bars, spalled concrete, honeycombing, realistic photo',
            'spalling concrete revealing rusty steel reinforcement bars, damaged reinforced concrete beam, realistic photo',
            'concrete cover broken off showing orange rusted rebar and porous honeycomb concrete, realistic photo'],
}
NEG = 'cartoon, painting, drawing, text, watermark, blurry, people, sky, window, door, plants'

def ruido_suave(n, rng, amp, suav=25):
    v = np.cumsum(np.random.default_rng(rng.randrange(1 << 30)).normal(0, 1, n)); v = cv2.GaussianBlur(v.reshape(1, -1).astype(np.float32), (0, 0), suav).ravel()
    v = (v - v.min()) / (np.ptp(v) + 1e-6); return (v - 0.5) * 2 * amp

def zona_humedad(mask, rng):
    """franja irregular en la base de un paño de muro grande (devuelve máscara 0/1 o None)"""
    n, cc, st, _ = cv2.connectedComponentsWithStats((mask == MURO).astype(np.uint8))
    cand = [k for k in range(1, n) if st[k, 4] > 0.03 * mask.size and st[k, 2] > 0.15 * mask.shape[1]]
    if not cand: return None
    k = rng.choice(cand); comp = cc == k; x, y, w, h = st[k, :4]
    out = np.zeros(mask.shape, np.uint8)
    xa = x + int(w * rng.uniform(0, 0.4)); xb = xa + int(w * rng.uniform(0.35, 0.9)); xb = min(xb, x + w)
    alto = h * rng.uniform(0.08, 0.25)
    borde = alto + ruido_suave(xb - xa, rng, alto * 0.45)
    for i, xx in enumerate(range(xa, xb)):
        ys = np.where(comp[:, xx])[0]
        if len(ys) == 0: continue
        base = ys.max(); out[max(ys.min(), int(base - borde[i])):base + 1, xx] = 1
    out &= comp.astype(np.uint8)
    return out if out.sum() > 2000 else None

def zona_acero(mask, rng):
    """mancha alargada dentro de una columna (vertical) o viga (horizontal)"""
    clase = rng.choice([COLUMNA, COLUMNA, BANDA])
    n, cc, st, _ = cv2.connectedComponentsWithStats((mask == clase).astype(np.uint8))
    cand = [k for k in range(1, n) if st[k, 4] > 1500 and min(st[k, 2], st[k, 3]) >= 45]   # columnas/vigas anchas: se ve el daño
    if not cand: return None
    k = rng.choice(cand); comp = (cc == k).astype(np.uint8); x, y, w, h = st[k, :4]
    out = np.zeros(mask.shape, np.uint8)
    if clase == COLUMNA:
        L = int(h * rng.uniform(0.15, 0.4)); y0 = y + int(rng.uniform(0, h - L)); cx = x + w // 2
        ax = (max(3, int(w * rng.uniform(0.3, 0.45))), L // 2); cv2.ellipse(out, (cx, y0 + L // 2), ax, 0, 0, 360, 1, -1)
    else:
        L = int(w * rng.uniform(0.1, 0.3)); x0 = x + int(rng.uniform(0, w - L)); cy = y + h // 2
        ax = (L // 2, max(3, int(h * rng.uniform(0.3, 0.45)))); cv2.ellipse(out, (x0 + L // 2, cy), ax, 0, 0, 360, 1, -1)
    ruido = cv2.GaussianBlur(np.random.default_rng(rng.randrange(1 << 30)).random(mask.shape).astype(np.float32), (0, 0), 6)
    out = (out.astype(bool) & (ruido > np.percentile(ruido, 25))).astype(np.uint8)
    out = cv2.morphologyEx(out, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8)) & comp
    return out if out.sum() > 1500 else None

def recorte_cuadrado(zona, H, W, margen=1.8, minimo=320):
    ys, xs = np.where(zona > 0); cy, cx = (ys.min() + ys.max()) // 2, (xs.min() + xs.max()) // 2
    lado = int(max(np.ptp(ys), np.ptp(xs)) * margen); lado = min(max(lado, minimo), H, W)
    y0 = int(np.clip(cy - lado // 2, 0, H - lado)); x0 = int(np.clip(cx - lado // 2, 0, W - lado))
    return y0, x0, lado

def pista(img_bgr, zona, clase, rng):
    """boceto inicial dentro de la zona: la IA parte de aquí y lo vuelve realista (strength < 1)"""
    out = img_bgr.astype(np.float32); z = zona.astype(bool)
    nr = np.random.default_rng(rng.randrange(1 << 30))
    ruido = cv2.GaussianBlur(nr.random(zona.shape).astype(np.float32), (0, 0), 9); ruido = (ruido - ruido.min()) / (np.ptp(ruido) + 1e-6)
    if clase == HUMEDAD:
        ys = np.where(z.any(1))[0]; t = np.zeros(zona.shape, np.float32)
        t[ys[0]:ys[-1] + 1] = np.linspace(0.35, 1.0, ys[-1] - ys[0] + 1)[:, None]          # más húmedo abajo
        osc = (0.55 + 0.3 * ruido) * t * rng.uniform(0.85, 1.0)
        out[z] = out[z] * (1 - osc[z, None])
        borde = z & ~cv2.erode(zona, np.ones((15, 15), np.uint8)).astype(bool)                # salitre en el borde superior
        sal = borde & (nr.random(zona.shape) < 0.35) & (np.arange(zona.shape[0])[:, None] < ys[0] + 0.5 * (ys[-1] - ys[0]))
        sal = cv2.dilate(sal.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool) & z
        out[sal] = 0.4 * out[sal] + 0.6 * 235
    else:
        gris = np.array([120, 125, 128], np.float32) * (0.75 + 0.5 * ruido[..., None])         # concreto roto, poroso
        out[z] = 0.35 * out[z] + 0.65 * gris[z]
        ys, xs = np.where(z); vertical = np.ptp(ys) > np.ptp(xs)
        n = rng.randint(2, 3)
        for i in range(n):                                                                  # varillas oxidadas
            if vertical:
                x = int(np.percentile(xs, 25 + 50 * i / max(n - 1, 1))); p1, p2 = (x, ys.min()), (x, ys.max())
            else:
                y = int(np.percentile(ys, 30 + 40 * i / max(n - 1, 1))); p1, p2 = (xs.min(), y), (xs.max(), y)
            lin = np.zeros(zona.shape, np.uint8); cv2.line(lin, p1, p2, 1, max(3, int(0.12 * min(np.ptp(xs), np.ptp(ys)) / n)))
            lin = lin.astype(bool) & z; out[lin] = np.array([40, 75, 140], np.float32) * rng.uniform(0.8, 1.2)
    return np.clip(out, 0, 255).astype(np.uint8)

def pintar(pipe, img_bgr, zona, prompt, rng, pasos=40, guia=9.0, fuerza=0.55, clase=HUMEDAD):
    img_bgr_orig = img_bgr
    img_bgr = pista(img_bgr, zona, clase, rng)
    H, W = zona.shape; y0, x0, L = recorte_cuadrado(zona, H, W)
    crop = cv2.cvtColor(img_bgr[y0:y0 + L, x0:x0 + L], cv2.COLOR_BGR2RGB); mz = zona[y0:y0 + L, x0:x0 + L]
    im512 = Image.fromarray(cv2.resize(crop, (512, 512), interpolation=cv2.INTER_AREA))
    m512 = Image.fromarray((cv2.resize(cv2.dilate(mz, np.ones((5, 5), np.uint8)), (512, 512), interpolation=cv2.INTER_NEAREST) * 255).astype(np.uint8))
    g = torch.Generator('cuda').manual_seed(rng.randrange(1 << 30))
    out = pipe(prompt=prompt, negative_prompt=NEG, image=im512, mask_image=m512, num_inference_steps=pasos,
               guidance_scale=guia, strength=fuerza, generator=g).images[0]
    out = cv2.resize(np.array(out), (L, L), interpolation=cv2.INTER_CUBIC)
    alfa = cv2.GaussianBlur(mz.astype(np.float32), (0, 0), 3)[..., None]          # borde suave, solo dentro de la zona
    crop0 = cv2.cvtColor(img_bgr_orig[y0:y0 + L, x0:x0 + L], cv2.COLOR_BGR2RGB)
    nuevo = (alfa * out + (1 - alfa) * crop0).astype(np.uint8)
    res = img_bgr_orig.copy(); res[y0:y0 + L, x0:x0 + L] = cv2.cvtColor(nuevo, cv2.COLOR_RGB2BGR)
    return res

def generar(src, dst, n_por_clase=20, semilla=0, fotos_permitidas=None, modelo='stable-diffusion-v1-5/stable-diffusion-inpainting'):
    rng = random.Random(semilla); src, dst = Path(src), Path(dst); dst.mkdir(parents=True, exist_ok=True)
    pipe = StableDiffusionInpaintPipeline.from_pretrained(modelo, torch_dtype=torch.float16, variant='fp16', safety_checker=None).to('cuda')
    pipe.set_progress_bar_config(disable=True)
    stems = sorted(p.stem for p in (src / 'img').glob('*.jpg'))
    if fotos_permitidas is not None: stems = [s for s in stems if s in set(fotos_permitidas)]
    registro, t0 = [], time.time()
    for clase, nombre_c, fz in [(HUMEDAD, 'humedad', zona_humedad), (ACERO, 'acero', zona_acero)]:
        hechos, intentos = 0, 0
        while hechos < n_por_clase and intentos < 20 * n_por_clase:
            intentos += 1; s = rng.choice(stems)
            img = cv2.imread(str(src / 'img' / f'{s}.jpg')); mk = cv2.imread(str(src / 'mask' / f'{s}.png'), 0)
            e = 1600 / max(img.shape[:2])
            if e < 1:
                img = cv2.resize(img, None, fx=e, fy=e, interpolation=cv2.INTER_AREA)
                mk = cv2.resize(mk, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_NEAREST)
            zona = fz(mk, rng)
            if zona is None: continue
            prompt = rng.choice(PROMPTS[clase])
            res = pintar(pipe, img, zona, prompt, rng, clase=clase)
            n = f'{nombre_c}{hechos:03d}__{s}'
            cv2.imwrite(str(dst / f'{n}.jpg'), res, [cv2.IMWRITE_JPEG_QUALITY, 95])
            cv2.imwrite(str(dst / f'{n}_pat.png'), zona * clase)
            registro.append({'archivo': n, 'origen': s, 'clase': nombre_c, 'prompt': prompt}); hechos += 1
            print(f'{nombre_c} {hechos}/{n_por_clase} ({time.time() - t0:.0f} s)', flush=True)
    json.dump(registro, open(dst / 'registro.json', 'w'), indent=1)
    return registro

if __name__ == '__main__':
    generar(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 20, int(sys.argv[4]) if len(sys.argv) > 4 else 0)
