"""Genera requirements-ci.lock: las mismas versiones de requirements.txt con los hashes SHA-256 de PyPI.

El CI instala con --require-hashes (SonarCloud githubactions:S8544): si un paquete publicado cambia, la
instalación falla en vez de traer código distinto. requirements.txt sigue sin hashes porque lo usa también
la EC2, cuyo Python es el del sistema.

    python3 scripts/generar_lock_ci.py              # regenera el lock (necesita uv y acceso a pypi.org)
    python3 scripts/generar_lock_ci.py --verificar  # sin red: falla si el lock no coincide con requirements.txt
"""
import re
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
REQUISITOS = RAIZ / 'requirements.txt'
LOCK = RAIZ / 'requirements-ci.lock'
# Entorno del job "Backend Django" del CI
PYTHON_CI = '3.14'
PLATAFORMA_CI = 'x86_64-manylinux_2_28'
CABECERA = (
    '# Generado por scripts/generar_lock_ci.py desde requirements.txt: mismas versiones, con los hashes\n'
    '# SHA-256 de PyPI (solo wheels), más las dependencias transitivas resueltas para el CI. No editar a mano; si cambias requirements.txt, vuelve a generarlo.\n\n'
)


def fijados(texto):
    """Pares (nombre normalizado, versión) de las líneas 'paquete==versión'."""
    pares = set()
    for linea in texto.splitlines():
        coincide = re.match(r'^\s*([A-Za-z0-9_.\-]+)==([^\s\;]+)', linea)
        if coincide:
            pares.add((re.sub(r'[-_.]+', '-', coincide.group(1)).lower(), coincide.group(2)))
    return pares


def generar():
    """Resuelve requirements.txt y sus dependencias transitivas para el entorno del CI, con hashes."""
    if not shutil.which('uv'):
        sys.exit('Se necesita uv para resolver el lock (pip install uv)')
    subprocess.run(['uv', 'pip', 'compile', str(REQUISITOS), '--output-file', str(LOCK), '--generate-hashes',
                    '--only-binary', ':all:', '--python-version', PYTHON_CI, '--python-platform', PLATAFORMA_CI,
                    '--no-header', '--quiet'], check=True)
    LOCK.write_text(CABECERA + LOCK.read_text())
    print(f'{LOCK.name}: {len(fijados(LOCK.read_text()))} paquetes')


def verificar():
    esperado, actual = fijados(REQUISITOS.read_text()), fijados(LOCK.read_text())
    # Cada versión de requirements.txt debe estar igual en el lock (el lock suma las transitivas)
    if not esperado <= actual:
        for nombre, version in sorted(esperado - actual):
            print(f'falta o difiere en el lock: {nombre}=={version}')
        sys.exit('requirements-ci.lock no coincide con requirements.txt: ejecuta python3 scripts/generar_lock_ci.py')
    print(f'{LOCK.name} coincide con requirements.txt ({len(esperado)} fijados, {len(actual)} en el lock)')


if __name__ == '__main__':
    verificar() if '--verificar' in sys.argv else generar()
