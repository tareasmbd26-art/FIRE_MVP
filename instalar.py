#!/usr/bin/env python3
"""
Instalador de FireTrace
Ejecuta esto una sola vez para instalar las dependencias necesarias.
"""
import subprocess
import sys
import os

print("=" * 50)
print("  FireTrace — Instalador de dependencias")
print("=" * 50)
print()

def instalar(paquete, nombre_visible=None):
    nombre = nombre_visible or paquete
    print(f"Instalando {nombre}...", end=" ", flush=True)
    try:
        subprocess.check_call(
            [sys.executable, "-m", "pip", "install", paquete, "--quiet"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        print("✓ OK")
        return True
    except subprocess.CalledProcessError:
        print("✗ Error")
        return False

print("Instalando dependencias...")
print()

ok1 = instalar("reportlab", "ReportLab (generación de PDF)")
ok2 = instalar("openpyxl", "OpenPyXL (importar desde Excel)")

print()
print("=" * 50)
if ok1:
    print("✓ Instalación completa.")
    print()
    print("Para abrir FireTrace, ejecuta:")
    print("  python firetrace.py")
else:
    print("⚠ Algunas dependencias no se instalaron.")
    print("  La app funciona igual, pero sin exportación PDF.")
    print()
    print("Para intentar instalar manualmente:")
    print("  pip install reportlab")
    print()
    print("Para abrir FireTrace de todas formas, ejecuta:")
    print("  python firetrace.py")

print("=" * 50)
input("\nPresiona Enter para cerrar...")
