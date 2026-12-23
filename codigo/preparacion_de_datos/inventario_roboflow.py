"""Lee SOLO los _annotations.coco.json de cada zip de Roboflow (sin descomprimir imágenes) y resume clases y tipo de máscara.
Uso: python inventario_roboflow.py "<carpeta con zips>"  → <carpeta>/_inventario.json y tabla en pantalla."""
import sys, json, zipfile, collections, re
from pathlib import Path
C = Path(sys.argv[1]); out = {}
for z in sorted(C.glob('*.zip')):
    try: zf = zipfile.ZipFile(z)
    except Exception as e: out[z.name] = dict(error=str(e)); continue
    info = dict(mb=round(z.stat().st_size / 2**20), imagenes=0, clases=collections.Counter(), poligonos=0, solo_caja=0, splits={}, licencia='')
    for n in zf.namelist():
        if n.lower().endswith('readme.roboflow.txt'):
            t = zf.read(n).decode('utf-8', 'ignore'); m = re.search(r'License:\s*(.+)', t); info['licencia'] = m.group(1).strip() if m else ''
            m = re.search(r'(https://universe\.roboflow\.com/\S+)', t); info['url'] = m.group(1) if m else ''
        if not n.endswith('_annotations.coco.json'): continue
        d = json.loads(zf.read(n)); cats = {c['id']: c['name'] for c in d['categories']}
        info['splits'][n.split('/')[0]] = len(d['images']); info['imagenes'] += len(d['images'])
        for a in d['annotations']:
            info['clases'][cats.get(a['category_id'], '?')] += 1
            s = a.get('segmentation')
            if s and (isinstance(s, dict) or any(len(p) >= 6 for p in s)): info['poligonos'] += 1
            else: info['solo_caja'] += 1
    info['clases'] = dict(info['clases'].most_common()); out[z.name] = info
json.dump(out, open(C / '_inventario.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
for k, v in out.items():
    if 'error' in v: print(k, 'ERROR', v['error']); continue
    print(f"{k[:58]:58} {v['mb']:>6} MB {v['imagenes']:>6} img  pol {v['poligonos']:>6} caja {v['solo_caja']:>5} | {v['licencia'][:20]:20} | " + ', '.join(f'{c}:{n}' for c, n in list(v['clases'].items())[:9]))
