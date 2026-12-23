"""Modelo de elementos con las variantes del 14-dic ("ajuste", "detalle", "ajuste_detalle") para el servidor.

Pesos: runs_local/elementos_nuevo/fold0..4/modelo.pt (copiar la carpeta de la variante ganadora) y
runs_local/elementos_nuevo/variante.txt con su nombre. Si no está esa carpeta, el servidor sigue usando v13d.
Las 8 primeras capas de DINOv2 son iguales en las 5 particiones: se calculan UNA vez; las 4 últimas y la cabeza, por partición.
"""
from pathlib import Path
import torch, torch.nn as nn, torch.nn.functional as F

B = Path(__file__).resolve().parent
RUTA = B / 'runs_local' / 'elementos_nuevo'
NC = 7
dev = 'cuda' if torch.cuda.is_available() else 'cpu'
VARIANTES = ('ajuste', 'detalle', 'ajuste_detalle')


def disponible():
    return (RUTA / 'variante.txt').exists() and all((RUTA / f'fold{f}' / 'modelo.pt').exists() for f in range(5))


def _bloque(a, b, k=3):
    return nn.Sequential(nn.Conv2d(a, b, k, padding=k // 2, bias=False), nn.BatchNorm2d(b), nn.ReLU(inplace=True))


def _cabeza(variante, d):
    if variante == 'ajuste':
        return nn.Sequential(nn.Conv2d(d, 256, 3, padding=1), nn.BatchNorm2d(256), nn.ReLU(inplace=True), nn.Conv2d(256, NC, 1))
    h = nn.Module()
    h.proy = nn.ModuleList([_bloque(d, 96, 1) for _ in range(4)])
    h.mezcla = _bloque(384, 192)
    h.bordes = nn.Sequential(nn.Conv2d(3, 32, 3, 2, 1, bias=False), nn.BatchNorm2d(32), nn.ReLU(inplace=True),
                             nn.Conv2d(32, 48, 3, 2, 1, bias=False), nn.BatchNorm2d(48), nn.ReLU(inplace=True))
    h.final = nn.Sequential(_bloque(240, 128), _bloque(128, 128), nn.Conv2d(128, NC, 1))
    return h


class Modelo:
    def __init__(self, variante, ruta=RUTA, folds=(0, 1, 2, 3, 4)):
        import copy
        from transformers import Dinov2Model
        assert variante in VARIANTES, variante
        self.variante = variante
        self.b = Dinov2Model.from_pretrained('facebook/dinov2-base').to(dev).eval().requires_grad_(False)
        self.colas, self.cabezas = [], []
        for f in folds:
            sd = torch.load(ruta / f'fold{f}' / 'modelo.pt', map_location='cpu', weights_only=True)
            sd = sd['model'] if isinstance(sd, dict) and 'model' in sd else sd
            h = _cabeza(variante, self.b.config.hidden_size)
            h.load_state_dict({k[2:]: v for k, v in sd.items() if k.startswith('h.')})
            propias = {k[2:]: v for k, v in sd.items() if k.startswith('b.')}
            if variante == 'detalle':
                assert not propias, 'detalle no debe traer pesos del codificador'
                capas, norma = self.b.encoder.layer[8:], self.b.layernorm
            else:
                capas, norma = copy.deepcopy(self.b.encoder.layer[8:]), copy.deepcopy(self.b.layernorm)
                faltan = []
                for i in range(4):
                    pre = f'encoder.layer.{8 + i}.'
                    parte = {k[len(pre):]: v for k, v in propias.items() if k.startswith(pre)}
                    if 'attention.q_proj.weight' in capas[i].state_dict() and 'attention.attention.query.weight' in parte:   # 15-dic (5090): transformers nuevo renombró las capas de atención; solo cambia el nombre, mismos tensores
                        for a, b2 in (('attention.attention.query.', 'attention.q_proj.'), ('attention.attention.key.', 'attention.k_proj.'),
                                      ('attention.attention.value.', 'attention.v_proj.'), ('attention.output.dense.', 'attention.o_proj.')):
                            parte = {(b2 + k[len(a):] if k.startswith(a) else k): v for k, v in parte.items()}
                    faltan +=capas[i].load_state_dict(parte, strict=True).missing_keys
                norma.load_state_dict({k[len('layernorm.'):]: v for k, v in propias.items() if k.startswith('layernorm.')})
                capas.to(dev).eval(); norma.to(dev).eval()
            self.colas.append((capas, norma)); self.cabezas.append(h.to(dev).eval())

    @torch.no_grad()
    def probs(self, x, tam):
        """x = foto normalizada (1, 3, H, W) -> suma sobre las particiones de softmax, al tamaño tam"""
        H, W = x.shape[-2:]; hh, ww = -(-H // 14) * 14, -(-W // 14) * 14
        xi = F.interpolate(x, size=(hh, ww), mode='bilinear', align_corners=False)
        def mapa(t): return t[:, 1:].transpose(1, 2).reshape(x.shape[0], -1, hh // 14, ww // 14).float()
        total = 0
        with torch.autocast('cuda', enabled=dev == 'cuda'):
            t = self.b.embeddings(xi); guardadas = {}
            for i in range(8):
                t = _paso(self.b.encoder.layer[i], t); guardadas[i + 1] = t
            for (capas, norma), h in zip(self.colas, self.cabezas):
                u = t; por_capa = dict(guardadas)
                for i in range(4):
                    u = _paso(capas[i], u); por_capa[9 + i] = u
                if self.variante == 'ajuste':
                    o = h(mapa(norma(u).float()).float())
                else:
                    fs = [mapa(norma(por_capa[k]).float()) for k in (3, 6, 9, 12)]
                    f = h.mezcla(torch.cat([p(r) for p, r in zip(h.proy, fs)], 1))
                    e = h.bordes(x)
                    f = F.interpolate(f, size=e.shape[-2:], mode='bilinear', align_corners=False)
                    o = h.final(torch.cat([f, e], 1))
                total = total + F.interpolate(o.float(), size=tam, mode='bilinear', align_corners=False).softmax(1)
        return total


def _paso(capa, t):
    s = capa(t)
    return s[0] if isinstance(s, tuple) else s
