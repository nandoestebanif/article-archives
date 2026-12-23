"""Rehace en grises y a 600 ppp solo las figuras del piloto (mapa + pendiente, intervalos del índice)."""
src = open(__file__.replace('figs_piloto_hd.py', 'figs_hd.py'), encoding='utf-8').read()
src = src[:src.index("for g in ('fig2_ubicacion.py'")] + src[src.index("correr('fig12_mapa_piloto.py'"):src.index("shutil.copy(OUT / '_fig5b.png'")]
exec(compile(src, 'figs_hd', 'exec'), {'__file__': __file__.replace('figs_piloto_hd.py', 'figs_hd.py'), '__name__': '__main__'})
