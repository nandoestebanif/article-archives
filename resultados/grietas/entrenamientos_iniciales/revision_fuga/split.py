import tarfile, re, random, json, sys, collections
from pathlib import Path
S = Path(__file__).parent
t = tarfile.open(r'E:\Projects\deep learning\SOCIS\descarga\descarga colab\dataset_unificado-002.tar.gz')
imgs = sorted(Path(m.name).name for m in t if m.isfile() and '/images/' in '/' + m.name)
def source_of(n):
    for s in ('cubit_labelme', 'cubit_v7', 'crackseg9k', 'dais'):
        if n.startswith(s): return s
    return n.split('_')[0]
grp = lambda n: re.sub(r'_\d+$', '', Path(n).stem)
gc, gs = collections.defaultdict(int), {}
for n in imgs: g = grp(n); gs[g] = source_of(n); gc[g] += 1
by = collections.defaultdict(list)
for g, s in gs.items(): by[s].append(g)
rng, so = random.Random(42), {}
for s, groups in by.items():
    groups = sorted(groups); rng.shuffle(groups); tot = sum(gc[g] for g in groups) * 0.10; at = av = 0
    for g in groups:
        c = gc[g]
        if at < tot: so[g] = 'test'; at += c
        elif av < tot: so[g] = 'val'; av += c
        else: so[g] = 'train'
sp = {n: so[grp(n)] for n in imgs}
print(len(imgs), collections.Counter(sp.values()))
json.dump(sp, open(S / 'split.json', 'w'))
ej = collections.defaultdict(list)
for n in imgs:
    if n.startswith('crackseg9k_'):
        k = n.split('_')[1]
        if len(ej[k]) < 3: ej[k].append(n)
    elif len(ej[source_of(n)]) < 3: ej[source_of(n)].append(n)
for k, v in ej.items(): print(k, v)
