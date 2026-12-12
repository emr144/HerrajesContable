"""
Script de despliegue para sincronizar las otras PCs.
Ejecutar UNA SOLA VEZ en cada PC (después de PC 1 que ya está lista).
"""

import os
import sys
import shutil
from pathlib import Path

# Configurar encoding para Windows
if sys.platform == "win32":
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

def desplegar():
    print("=" * 70)
    print("DESPLIEGUE DE SINCRONIZACIÓN MULTI-PC")
    print("=" * 70)
    print()
    
    # Verificar que estamos en el directorio correcto
    if not os.path.exists("database.py"):
        print("[X] Error: Este script debe ejecutarse en la carpeta de HerrajesContable")
        print("    Asegúrate de tener database.py, catalogo_visual.py, etc. en esta carpeta")
        return False
    
    # Archivos críticos que deben existir
    archivos_requeridos = {
        "sincronizador.py": "Módulo de sincronización (NUEVO)",
        "catalogo_visual.py": "Interfaz de búsqueda (ACTUALIZADO)",
        "precios_compartidos.py": "Sincronización de precios (ACTUALIZADO)",
        "database.py": "Conexión a BD (LIMPIADO)",
    }
    
    print("[*] Verificando archivos...")
    for archivo, desc in archivos_requeridos.items():
        if os.path.exists(archivo):
            print(f"    [OK] {archivo:30} - {desc}")
        else:
            print(f"    [X] {archivo:30} - FALTA")
            return False
    
    print()
    print("[*] Verificando configuración...")
    if not os.path.exists(".env"):
        print("    [!] Archivo .env no encontrado")
        print("        Asegúrate de tener:")
        print("        DATABASE_URL=postgresql://user:password@db.supabase.co:5432/postgres")
        return False
    else:
        print("    [OK] .env existe")
    
    print()
    print("[*] Importando módulos para verificar...")
    try:
        import database
        import precios_compartidos
        from sincronizador import sincronizador
        import catalogo_visual
        print("    [OK] Todas las importaciones exitosas")
    except Exception as e:
        print(f"    [X] Error en importación: {e}")
        return False
    
    print()
    print("[*] Testeando conexión a SQLite local...")
    try:
        conn = database.conectar()
        if conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM productos")
            count = cursor.fetchone()[0]
            conn.close()
            print(f"    [OK] SQLite funcionando - {count} productos en caché")
        else:
            print("    [X] No se pudo conectar a SQLite")
            return False
    except Exception as e:
        print(f"    [X] Error SQLite: {e}")
        return False
    
    print()
    print("[*] Testeando conexión a Supabase...")
    try:
        conn = database.conectar_supabase()
        if conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM public.productos")
            count = cursor.fetchone()[0]
            conn.close()
            print(f"    [OK] Supabase funcionando - {count} productos en nube")
        else:
            print("    [!] Supabase no disponible (normal si no hay internet)")
    except Exception as e:
        print(f"    [!] Supabase: {e}")
    
    print()
    print("[*] Testeando sincronización...")
    try:
        result = sincronizador.sincronizar_catalogo_seguro()
        if result:
            print("    [OK] Sincronización exitosa")
        else:
            print("    [X] Sincronización falló")
            return False
    except Exception as e:
        print(f"    [X] Error en sincronización: {e}")
        return False
    
    print()
    print("=" * 70)
    print("[OK] DESPLIEGUE COMPLETADO EXITOSAMENTE")
    print("=" * 70)
    print()
    print("La próxima vez que busques un producto, se sincronizará automáticamente")
    print("desde Supabase con datos de las otras 3 PCs.")
    print()
    print("Para iniciar HerrajesContable:")
    print("    python main.py")
    print()
    
    return True

if __name__ == "__main__":
    success = desplegar()
    sys.exit(0 if success else 1)

