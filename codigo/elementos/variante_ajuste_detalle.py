"""Las dos mejoras juntas: las 4 últimas capas de DINOv2 aprenden ("ajuste") + la cabeza nueva ("detalle").
  python -X utf8 variante_ajuste_detalle.py probar --datos datos
  python -X utf8 variante_ajuste_detalle.py entrenar --datos datos [0 1 2 3 4]
"""
import sys
modo = sys.argv.pop(1) if len(sys.argv) > 1 else 'probar'
import entrenar_elementos_variantes as V          # lee --datos / --semilla de sys.argv


class AjusteDetalle(V.Detalle):
    ajusta = True

    def __init__(self, nombre):
        super().__init__(nombre)
        for bloque_ in self.b.encoder.layer[-4:]: bloque_.requires_grad_(True)
        self.b.layernorm.requires_grad_(True)


V.VARIANTES['ajuste_detalle'] = (AjusteDetalle, 'facebook/dinov2-base')

if __name__ == '__main__':
    if modo == 'probar': V.correr('ajuste_detalle', 0, corto=True); print('PRUEBA OK')
    else:
        for f in [int(a) for a in V.args[1:]] or range(5): V.correr('ajuste_detalle', f)
        V.comparar()
