import tkinter as tk
from tkinter import messagebox
import os
import sys
import traceback
import ctypes
from PIL import Image, ImageTk
import ttkbootstrap as tb
from ttkbootstrap.constants import *

# --- IMPORTACIÓN DE TUS MÓDULOS ---
try:
    import styles as st  
    import presupuesto_visual
    import gestion_clientes
    import gestion_proveedores
    import gestion_productos
    import historial_ventas
    import importar_excel
    import pedidos_fabrica
    import gestion_cuentas_fabrica
    import database
    import precios_compartidos
    import migraciones # Importar el nuevo módulo de migraciones
except ImportError as e:
    print(f"❌ Error al importar módulos: {e}")
    input("Presiona Enter para salir...")
    sys.exit()

class App(tb.Window):
    def __init__(self):
        self._aplicar_dpi_awareness()
        super().__init__(themename=st.THEME_NAME)
        
        try:
            # 1. Cargar Estética
            st.actualizar_fuentes()
            st.configurar_estilos_ttk()
            st.aplicar_estilo_ventana(self)

            self.title("Herrajes Contable - Panel de Gestión")
            self.resizable(True, True)
            self.configurar_icono_app()
            self.tab_icons = {}
            self.after(0, self._ajustar_tamano_ventana)

            # Configurar la lista desplegable nativa del Combobox.
            self.option_add('*TCombobox*Listbox.background', st.BG_INPUT)
            self.option_add('*TCombobox*Listbox.foreground', st.TEXT_PRIMARY)
            self.option_add('*TCombobox*Listbox.selectBackground', st.ACCENT)
            
            self.notebook = tb.Notebook(self, bootstyle="primary")
            self.notebook.pack(pady=(20, 0), padx=0, fill="both", expand=True)
            
            # --- Montar solapas ---
            self.agregar_pestana(" VENTA", "venta", presupuesto_visual)
            self.agregar_pestana("📚 PRODUCTOS", "productos", gestion_productos)
            self.agregar_pestana("👥 CLIENTES", "clientes", gestion_clientes)
            self.agregar_pestana("📜 HISTORIAL", "historial", historial_ventas)
            self.agregar_pestana("🚚 PROVEEDORES", "proveedores", gestion_proveedores)
            self.agregar_pestana("📦 IMPORTAR", "importar", importar_excel)
            self.agregar_pestana("🏭 PEDIDOS", "pedidos", pedidos_fabrica)
            self.agregar_pestana("💰 CUENTAS FÁBRICA", "cuentas", gestion_cuentas_fabrica)

            self.notebook.bind("<<NotebookTabChanged>>", self._on_tab_changed)
            self.crear_menu_superior()
            
        except Exception as e:
            print("❌ Error durante la inicialización de la interfaz:")
            traceback.print_exc()

    def _aplicar_dpi_awareness(self):
        if os.name != "nt":
            return
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass

    def _ajustar_tamano_ventana(self):
        try:
            self.update_idletasks()
            ancho_pantalla = self.winfo_screenwidth()
            alto_pantalla = self.winfo_screenheight()
            ancho = min(max(1100, int(ancho_pantalla * 0.92)), ancho_pantalla)
            alto = min(max(720, int(alto_pantalla * 0.92)), alto_pantalla)
            x = max(0, (ancho_pantalla - ancho) // 2)
            y = max(0, (alto_pantalla - alto) // 2)
            self.geometry(f"{ancho}x{alto}+{x}+{y}")
            self.minsize(1000, 700)
        except Exception:
            pass

    def configurar_icono_app(self):
        try:
            base_dir = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
            ruta_ico = os.path.join(base_dir, "img", "avocado.ico")
            if os.path.exists(ruta_ico):
                img = Image.open(ruta_ico)
                self.icono_ref = ImageTk.PhotoImage(img)
                self.iconphoto(True, self.icono_ref)
        except: 
            pass

    def crear_menu_superior(self):
        menubar = tk.Menu(self)
        self.config(menu=menubar)
        archivo_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="☁️ Archivo & Nube", menu=archivo_menu)
        archivo_menu.add_command(label="⚙️ Configurar Letra", command=self.abrir_configuracion_fuente)
        archivo_menu.add_separator()
        archivo_menu.add_command(label="🛠️ Actualizar Estructura DB", command=migraciones.ejecutar_todas_las_migraciones)
        archivo_menu.add_command(label="Salir", command=self.quit)

    def abrir_configuracion_fuente(self):
        ventana_cfg = tk.Toplevel(self)
        ventana_cfg.title("Configurar Tamaño de Letra")
        ventana_cfg.resizable(False, False) 
        st.aplicar_estilo_ventana(ventana_cfg)
        
        tk.Label(ventana_cfg, text="Seleccione el tamaño de letra:", 
                 font=st.FONT_LABEL, bg=st.BG_MAIN, fg="white").pack(pady=20)
        
        def cambiar(nivel):
            factor = st.NIVELES_FUENTE[nivel]
            st.guardar_factor_fuente(factor)
            st.actualizar_fuentes()
            st.configurar_estilos_ttk()
            self.update_idletasks()
            ventana_cfg.destroy()

        def reiniciar_programa():
            self.destroy()
            os.execl(sys.executable, sys.executable, *sys.argv)

        for nivel in st.NIVELES_FUENTE.keys():
            btn = tb.Button(ventana_cfg, text=nivel, command=lambda n=nivel: cambiar(n), bootstyle="primary")
            btn.pack(fill="x", padx=50, pady=8)

        tk.Frame(ventana_cfg, height=2, bg=st.BG_CARD).pack(fill="x", pady=20)
        btn_restart = tb.Button(ventana_cfg, text="🔄 REINICIAR APLICACIÓN", command=reiniciar_programa, bootstyle="primary")
        btn_restart.pack(fill="x", padx=50, pady=(0, 20))

    def agregar_pestana(self, titulo_completo, icon_name, modulo):
        try:
            frame_contenido = modulo.montar_interfaz(self.notebook)
            base_path = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
            icon_path = os.path.join(base_path, "img", f"{icon_name}.png")
            texto_titulo = titulo_completo.split(" ", 1)[-1]

            if os.path.exists(icon_path):
                img = Image.open(icon_path).resize((22, 22), Image.Resampling.LANCZOS)
                image = ImageTk.PhotoImage(img)
                self.tab_icons[icon_name] = image
                self.notebook.add(frame_contenido, text=texto_titulo, image=image, compound=tk.LEFT)
            else:
                self.notebook.add(frame_contenido, text=titulo_completo)
        except Exception as e:
            print(f"⚠️ Error al montar pestaña '{titulo_completo}': {e}")
            lbl_error = tk.Label(self.notebook, text=f"Error en módulo: {e}", fg="red", bg="#1a1a1a")
            self.notebook.add(lbl_error, text=titulo_completo)

    def _on_tab_changed(self, _):
        try:
            tab_actual = self.notebook.tab(self.notebook.select(), "text")
            if "VENTA" in tab_actual:
                presupuesto_visual.recargar_configuracion_compartida()
            elif "PRODUCTOS" in tab_actual: gestion_productos.cargar_productos()
            elif "CLIENTES" in tab_actual: gestion_clientes.cargar_clientes()
            elif "HISTORIAL" in tab_actual: historial_ventas.cargar_historial()
            elif "PROVEEDORES" in tab_actual: gestion_proveedores.cargar_proveedores()
            elif "PEDIDOS" in tab_actual: pedidos_fabrica.cargar_pedidos_pendientes()
        except Exception as e:
            messagebox.showerror(
                "Error al actualizar la pantalla",
                f"No se pudieron cargar los datos compartidos.\n\n{e}",
                parent=self,
            )

# --- BLOQUE DE EJECUCIÓN PRINCIPAL ---
if __name__ == "__main__":
    try:
        print("⚙️ Iniciando conexión con la base de datos local y aplicando migraciones...")
        # 1. Ejecutar todas las migraciones al inicio para asegurar la estructura
        migraciones.ejecutar_todas_las_migraciones()
        try:
            precios_compartidos.inicializar()
        except Exception as e:
            messagebox.showerror(
                "Supabase no disponible",
                f"El catálogo compartido no pudo sincronizarse. Las funciones de precios "
                f"quedarán bloqueadas hasta recuperar la conexión.\n\n{e}",
            )
        
        print("🎨 Preparando interfaz gráfica...")
        app = App()
        print("✅ Aplicación lista.")
        app.mainloop()
        
    except Exception as e:
        print("\n" + "="*50)
        print("❌ ERROR CRÍTICO AL INICIAR EL PROGRAMA")
        print("="*50)
        traceback.print_exc()
        print("="*50)
        input("\nPresiona Enter para cerrar esta ventana...")