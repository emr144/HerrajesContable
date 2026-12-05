import os
import sys
import shutil
import subprocess
<<<<<<< HEAD
import tempfile

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE_DIR)

# Datos del usuario que viven junto al .exe y no deben perderse al reconstruir
DATOS_USUARIO = ["herrajes.db", "ruta_db.txt", ".env", "font_config.txt"]
CARPETAS_USUARIO = ["comprobantes", "pedidos_pdf", "presupuestos_pdf", "reportes", "imagenes_productos"]
=======
>>>>>>> 5624bafd76b7a2dbd826bb79ea62adb8f35b241e

def crear_acceso_directo(target_exe, icon_path):
    """Crea un acceso directo en el Escritorio automáticamente."""
    try:
        import win32com.client
        shell = win32com.client.Dispatch('WScript.Shell')
        
        # Usamos SpecialFolders: encuentra el Escritorio real (aunque uses OneDrive)
        desktop = shell.SpecialFolders("Desktop")
        path_link = os.path.join(desktop, "Herrajes Contable.lnk")
        
        shortcut = shell.CreateShortcut(path_link)
        shortcut.TargetPath = target_exe
        shortcut.WorkingDirectory = os.path.dirname(target_exe)
        shortcut.IconLocation = f"{icon_path},0"
        shortcut.save()
        print(f"Acceso directo creado en el Escritorio: {path_link}")
    except Exception as e:
        print(f"No se pudo crear el acceso directo automáticamente: {e}")

def instalar_dependencia():
    print("⏳ Instalando todas las dependencias (PyInstaller, Pandas, Openpyxl, pywin32)...")
<<<<<<< HEAD
    subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller", "pywin32", "pandas", "openpyxl", "ttkbootstrap", "fpdf", "pillow", "python-dotenv"])
=======
    subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller", "pywin32", "pandas", "openpyxl", "ttkbootstrap", "fpdf", "pillow"])
>>>>>>> 5624bafd76b7a2dbd826bb79ea62adb8f35b241e

def crear_ejecutable():
    print("\n" + "="*50)
    print(" INICIANDO CONSTRUCCIÓN DE HERRAJES CONTABLE ")
    print("="*50)

    # 1. Limpiar construcciones previas
<<<<<<< HEAD
    # Respaldar datos del usuario que estén dentro de dist antes de limpiar
    respaldo = os.path.join(tempfile.gettempdir(), "herrajes_respaldo_datos")
    dist_prev = os.path.join("dist", "HerrajesContable")
    if os.path.isdir(dist_prev):
        shutil.rmtree(respaldo, ignore_errors=True)
        os.makedirs(respaldo, exist_ok=True)
        for nombre in DATOS_USUARIO + CARPETAS_USUARIO:
            origen = os.path.join(dist_prev, nombre)
            if os.path.isdir(origen):
                shutil.copytree(origen, os.path.join(respaldo, nombre))
            elif os.path.isfile(origen):
                shutil.copy2(origen, os.path.join(respaldo, nombre))

=======
>>>>>>> 5624bafd76b7a2dbd826bb79ea62adb8f35b241e
    if os.path.exists("dist"):
        try:
            shutil.rmtree("dist")
            print("🧹 Carpeta 'dist' limpiada.")
        except PermissionError:
            print("\n" + "!"*50)
            print("❌ ERROR: No se puede borrar la carpeta 'dist'.")
            print("Asegúrate de que el programa 'HerrajesContable.exe' esté CERRADO.")
            print("!"*50 + "\n")
            sys.exit(1)
    
    if not os.path.exists("img"):
        print("ADVERTENCIA: No se encontró la carpeta 'img'. El ícono no se cargará.")
        os.makedirs("img", exist_ok=True)

    # 2. Definir argumentos de PyInstaller
    # --noconfirm: Sobrescribir sin preguntar
    # --onedir: Crear una carpeta (más rápido y seguro para bases de datos)
    # --windowed: No mostrar la consola negra al abrir
    # --icon: Tu ícono de avocado
    # --name: Nombre del archivo final
    args = [
        'main.py',
        '--noconfirm',
        '--onedir',
        '--windowed',
        '--name=HerrajesContable',
        '--add-data=styles.py;.', # Incluimos estilos
        # Incluir migraciones explícitamente si es necesario, aunque PyInstaller suele detectarlas
        '--hidden-import=migracion_actualizar_listas',
<<<<<<< HEAD
        '--hidden-import=PIL._tkinter_finder',
        '--hidden-import=dotenv',
        '--collect-all=ttkbootstrap',
        '--collect-submodules=fpdf',
=======
>>>>>>> 5624bafd76b7a2dbd826bb79ea62adb8f35b241e
        '--clean'
    ]

    # Si existe el ícono, lo agregamos al ejecutable
    icono_path = os.path.join("img", "avocado.ico")
    if os.path.exists(icono_path):
        print(f"🥑 Ícono encontrado: {icono_path}")
        args.append(f'--icon={icono_path}')
        args.append(f'--add-data=img;img') # Incluimos la carpeta img dentro del exe
    else:
        print("⚠️  No se encontró 'img/avocado.ico'. Se usará el ícono por defecto.")

    # 3. Ejecutar PyInstaller
    import PyInstaller.__main__
    PyInstaller.__main__.run(args)

    # 4. Post-Procesamiento: Copiar configuración de Drive si existe
    dist_folder = os.path.join("dist", "HerrajesContable")
    exe_path = os.path.abspath(os.path.join(dist_folder, "HerrajesContable.exe"))
    
<<<<<<< HEAD
    # Restaurar datos respaldados; si no hay, usar los del proyecto
    for nombre in DATOS_USUARIO + CARPETAS_USUARIO:
        destino = os.path.join(dist_folder, nombre)
        for origen in (os.path.join(respaldo, nombre), nombre):
            if os.path.isdir(origen):
                shutil.copytree(origen, destino, dirs_exist_ok=True)
                break
            if os.path.isfile(origen):
                shutil.copy2(origen, destino)
                break
    print("☁️ Configuración y datos copiados junto al ejecutable.")
=======
    if os.path.exists("ruta_db.txt"):
        shutil.copy2("ruta_db.txt", os.path.join(dist_folder, "ruta_db.txt"))
        print("☁️ Configuración de Google Drive copiada al ejecutable.")
>>>>>>> 5624bafd76b7a2dbd826bb79ea62adb8f35b241e

    # 5. Crear Acceso Directo
    if os.path.exists(exe_path):
        crear_acceso_directo(exe_path, exe_path)

    print("\n" + "="*50)
    print(" ✅ ¡CONSTRUCCIÓN EXITOSA!")
    print(f" 📂 Carpeta del programa: {dist_folder}")
    print(" 🚀 Busca el ícono 'Herrajes Contable' en tu ESCRITORIO.")
    print("="*50 + "\n")

if __name__ == "__main__":
    try:
        # Verificamos que todo lo necesario esté presente antes de compilar
        import PyInstaller
        import win32com.client
        import pandas
        import openpyxl
        import ttkbootstrap
<<<<<<< HEAD
        import fpdf
        import PIL
        import dotenv
=======
>>>>>>> 5624bafd76b7a2dbd826bb79ea62adb8f35b241e
    except ImportError:
        instalar_dependencia()
    
    crear_ejecutable()
