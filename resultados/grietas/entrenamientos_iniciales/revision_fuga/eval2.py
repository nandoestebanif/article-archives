import tarfile, json
from pathlib import Path
import numpy as np, cv2, torch, segmentation_models_pytorch as smp
S = Path(__file__).parent; B = Path(r'E:\Projects\deep learning\SOCIS'); d = S / 'test'
sp = json.load(open(S / 'split.json')); fuga = set(json.load(open(S / 'fuga.json')))
test = [n for n, v in sp.items() if v == 'test']; stems = {Path(n).stem for n in test}
if not (d / 'masks').exists():
    with tarfile.open(B / 'descarga/descarga colab/dataset_unificado-002.tar.gz') as t:
        for m in t:
            p = m.name.split('/')
            if m.isfile() and ('images' in p or 'masks' in p) and p[-1].rsplit('.', 1)[0] in stems:
                q = d / ('masks' if 'masks' in p else 'images'); q.mkdir(parents=True, exist_ok=True); (q / p[-1]).write_bytes(t.extractfile(m).read())
imgs = {p.stem: p for p in (d / 'images').iterdir()}; msks = {p.stem: p for p in (d / 'masks').iterdir()}
print('extraidas', len(imgs), len(msks))
ck = torch.load(B / 'descarga/best.pt', map_location='cuda', weights_only=False); a = ck.get('args', {})
print('pesos:', {k: a.get(k) for k in ('arch', 'encoder', 'img')})
M = smp.DeepLabV3Plus if 'deeplab' in str(a.get('arch', 'deeplab')).lower() else smp.Unet
net = M(encoder_name=a.get('encoder', 'efficientnet-b3'), encoder_weights=None, in_channels=3, classes=1).cuda().eval(); net.load_state_dict(ck['model'])
MEAN = np.array([0.485, 0.456, 0.406], np.float32); STD = np.array([0.229, 0.224, 0.225], np.float32)
acc = {k: np.zeros(3) for k in ('todas', 'con fuga', 'sin fuga')}
for i, n in enumerate(test):
    s = Path(n).stem
    x = cv2.cvtColor(cv2.imread(str(imgs[s])), cv2.COLOR_BGR2RGB); x = cv2.resize(x, (512, 512), interpolation=cv2.INTER_LINEAR)
    g = cv2.resize((cv2.imread(str(msks[s]), 0) > 0).astype(np.uint8), (512, 512), interpolation=cv2.INTER_NEAREST) > 0
    t = torch.from_numpy(((x / 255.0 - MEAN) / STD).transpose(2, 0, 1).astype(np.float32))[None].cuda()
    with torch.no_grad():
        p = sum(torch.sigmoid(net(t.flip(f) if f else t)).flip(f) if f else torch.sigmoid(net(t)) for f in ([], [3], [2], [2, 3])) / 4
    pr = p[0, 0].cpu().numpy() > 0.5
    c = np.array([(pr & g).sum(), (pr & ~g).sum(), (~pr & g).sum()], float)
    for k in ('todas', 'con fuga' if n in fuga else 'sin fuga'): acc[k] += c
for k, (tp, fp, fn) in acc.items():
    print(f'{k:9s} Dice {2*tp/(2*tp+fp+fn):.3f}  IoU {tp/(tp+fp+fn):.3f}  P {tp/(tp+fp):.3f}  R {tp/(tp+fn):.3f}')
