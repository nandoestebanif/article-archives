import tarfile, re, json, collections
from pathlib import Path
import numpy as np, cv2, torch, segmentation_models_pytorch as smp
S = Path(__file__).parent; B = Path(r'E:\Projects\deep learning\SOCIS')
sp = json.load(open(S / 'split.json'))


def original(n):
    s = Path(n).stem
    for pref, k in (('crackseg9k_CRACK500_', 2), ('crackseg9k_GAPS384_', 2), ('crackseg9k_Rissbilder', 4), ('crackseg9k_Volker', 4)):
        if s.startswith(pref): return re.sub(r'(_\d+){%d}$' % k, '', s)
    if s.startswith('cubit_'): return 'cubit_' + re.search(r'(IMG_\d+|[^_]+_\d+)(?=_\d+$)|.*', s.split('_', 2)[2]).group(0)
    return re.sub(r'_\d+$', '', s)


tr = {original(n) for n, v in sp.items() if v == 'train'}
test = [n for n, v in sp.items() if v == 'test']
fuga = {n for n in test if original(n) in tr}
src = lambda n: n.split('_')[1] if n.startswith('crackseg9k') else n.split('_')[0]
print('prueba', len(test), '| comparten foto original con entrenamiento:', len(fuga), f'({100*len(fuga)/len(test):.0f} %)')
print(collections.Counter(src(n) for n in fuga).most_common())
json.dump(sorted(fuga), open(S / 'fuga.json', 'w'))

