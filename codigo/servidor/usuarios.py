"""Usuarios de la app (para el servidor). Se guarda solo la huella de la contraseña, no la contraseña.

  python usuarios.py agregar NOMBRE --admin   el administrador: crea y quita usuarios desde la app (una sola vez)
  python usuarios.py agregar NOMBRE      (pide la contraseña dos veces; mínimo 8 caracteres)
  python usuarios.py quitar NOMBRE
  python usuarios.py lista
El archivo es usuarios.json, junto a este script. El servidor lo relee en cada pedido: no hace falta reiniciarlo.
"""
import sys, json, os, re, hashlib, hmac, getpass, threading
from pathlib import Path

ARCHIVO = Path(os.environ.get('SOCIS_USUARIOS') or Path(__file__).with_name('usuarios.json'))
VUELTAS = 100_000

def leer():
    return json.loads(ARCHIVO.read_text(encoding='utf-8')) if ARCHIVO.exists() else None

def huella(clave, sal):
    return hashlib.pbkdf2_hmac('sha256', clave.encode('utf-8'), bytes.fromhex(sal), VUELTAS).hex()

CERROJO = threading.Lock()

def guardar(u):
    t = ARCHIVO.with_suffix('.tmp'); t.write_text(json.dumps(u, indent=1), encoding='utf-8'); os.replace(t, ARCHIVO)

def agregar(nombre, clave, admin=False):
    """crea el usuario o le cambia la contraseña (quien ya era administrador lo sigue siendo)"""
    nombre = nombre.strip().lower()
    if not re.fullmatch(r'[a-z0-9._-]{3,30}', nombre): raise ValueError('el usuario: 3 a 30 letras, números, punto o guion, sin espacios')
    if len(clave) < 8: raise ValueError('la contraseña necesita al menos 8 caracteres')
    with CERROJO:
        u = leer() or {}; sal = os.urandom(16).hex()
        u[nombre] = dict(sal=sal, huella=huella(clave, sal), admin=bool(admin or u.get(nombre, {}).get('admin')))
        guardar(u)

def quitar(nombre):
    nombre = nombre.strip().lower()
    with CERROJO:
        u = leer() or {}
        if nombre not in u: raise ValueError('no existe ese usuario')
        if u[nombre].get('admin') and sum(bool(r.get('admin')) for r in u.values()) == 1: raise ValueError('es el único administrador: no se puede quitar')
        del u[nombre]; guardar(u)

def es_admin(nombre):
    return bool((leer() or {}).get(nombre or '', {}).get('admin'))

def lista():
    return [dict(nombre=n, admin=bool(r.get('admin'))) for n, r in sorted((leer() or {}).items())]

def valido(nombre, clave):
    r = (leer() or {}).get(nombre.strip().lower())
    return bool(r) and hmac.compare_digest(huella(clave, r['sal']), r['huella'])

if __name__ == '__main__':
    orden = sys.argv[1] if len(sys.argv) > 1 else 'lista'
    admin = '--admin' in sys.argv
    if orden == 'agregar' and len(sys.argv) > 2:
        a = getpass.getpass('Contraseña (no se ve al escribir): '); b = getpass.getpass('Otra vez: ')
        if a != b: sys.exit('No coinciden.')
        try: agregar(sys.argv[2], a, admin)
        except ValueError as ex: sys.exit(str(ex))
        print('usuario guardado:', sys.argv[2].strip().lower(), '(administrador)' if es_admin(sys.argv[2].strip().lower()) else '')
    elif orden == 'quitar' and len(sys.argv) > 2:
        try: quitar(sys.argv[2]); print('listo')
        except ValueError as ex: sys.exit(str(ex))
    else:
        print('usuarios:', ', '.join(x['nombre'] + (' (admin)' if x['admin'] else '') for x in lista()) or '(ninguno)')
