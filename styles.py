import tkinter as tk
from tkinter import ttk
import tkinter.font as tkfont
import ttkbootstrap as tb
import os
import ctypes

<<<<<<< HEAD
# Paleta carbón y azul acero compartida por widgets Tk y ttkbootstrap.
THEME_NAME = "darkly"
BG_MAIN = "#212121"
BG_CARD = "#303030"
BG_INPUT = "#333333"
TABLE_HEADER = "#1F2B40"
ACCENT = "#3B5F82"
TEXT_PRIMARY = "#F5F5F5"
TEXT_SECONDARY = "#D0D0D0"
RED_ERROR = ACCENT
ORANGE = ACCENT
=======
# ==========================================
# PALETA SLATE & EMERALD (Puro Tkinter)
# ==========================================
BG_MAIN = "#0F172A"       # Fondo profundo (Slate 900)
BG_CARD = "#1E293B"       # Contenedores (Slate 800)
BG_INPUT = "#334155"      # Inputs (Slate 700)
ACCENT = "#10B981"        # Emerald 500
TEXT_PRIMARY = "#F8FAFC"  # Slate 50
TEXT_SECONDARY = "#94A3B8" # Slate 400
RED_ERROR = "#F43F5E"     # Rose 500
ORANGE = "#D97706"        # Naranja para avisos/edición
>>>>>>> 5624bafd76b7a2dbd826bb79ea62adb8f35b241e

# Medidas predefinidas para la escala de fuente
NIVELES_FUENTE = {
    "Pequeño (80%)": 0.8,
    "Normal (100%)": 1.0,
    "Grande (120%)": 1.2,
    "Muy Grande (150%)": 1.5,
    "Gigante (200%)": 2.0,
    "Ultra Gigante (240%)": 2.4
}

# Configuración de fuentes
<<<<<<< HEAD
=======
FONT_SIZE_FACTOR = 1.0
>>>>>>> 5624bafd76b7a2dbd826bb79ea62adb8f35b241e
FONT_INPUT = None
FONT_LABEL = None
FONT_NORMAL = None
FONT_TITLE = None


    
def cargar_factor_fuente():
    try:
        if os.path.exists("font_config.txt"):
            with open("font_config.txt", "r") as f:
                return float(f.read().strip())
    except: pass
    return 1.0

def guardar_factor_fuente(factor):
    with open("font_config.txt", "w") as f:
        f.write(str(factor))


def detectar_escala_dpi():
    if os.name != "nt":
        return 1.0
    try:
        user32 = ctypes.windll.user32
        hdc = user32.GetDC(0)
        if hdc:
            dpi_x = ctypes.windll.gdi32.GetDeviceCaps(hdc, 88)
            dpi_y = ctypes.windll.gdi32.GetDeviceCaps(hdc, 90)
            user32.ReleaseDC(0, hdc)
            if dpi_x and dpi_y:
                return max(dpi_x, dpi_y) / 96.0
    except Exception:
        pass
    return 1.0


def calcular_factor_escala_total():
    base = cargar_factor_fuente()
    dpi_factor = detectar_escala_dpi()
    factor_total = base * dpi_factor
    return max(0.8, min(2.4, factor_total))


def actualizar_fuentes():
    global FONT_INPUT, FONT_LABEL, FONT_NORMAL, FONT_TITLE
    f = calcular_factor_escala_total()
    try:
        # Usamos objetos Font de tkinter para permitir actualizaciones en tiempo real.
        # Verificamos si ya son objetos Font comparando si tienen el método 'configure'
        if FONT_LABEL is None or not hasattr(FONT_LABEL, 'configure'):
            FONT_LABEL = tkfont.Font(family="Segoe UI", size=int(10 * f), weight="bold")
            FONT_NORMAL = tkfont.Font(family="Segoe UI", size=int(10 * f))
            FONT_INPUT = tkfont.Font(family="Segoe UI", size=int(10 * f))
            FONT_TITLE = tkfont.Font(family="Segoe UI", size=int(16 * f), weight="bold")
        else:
            FONT_LABEL.configure(size=int(10 * f))
            FONT_NORMAL.configure(size=int(10 * f))
            FONT_INPUT.configure(size=int(10 * f))
            FONT_TITLE.configure(size=int(16 * f))
    except Exception:
        # Fallback si se llama antes de iniciar Tkinter (root no existe)
        FONT_LABEL = ("Segoe UI", int(10 * f), "bold")
        FONT_NORMAL = ("Segoe UI", int(10 * f))
        FONT_INPUT = ("Segoe UI", int(10 * f))
        FONT_TITLE = ("Segoe UI", int(16 * f), "bold")

def configurar_estilos_ttk():
<<<<<<< HEAD
    """Aplica tipografía, espaciado y colores compartidos a los widgets ttk."""
    style = tb.Style.get_instance() or tb.Style(theme=THEME_NAME)
    f = calcular_factor_escala_total()

    style.configure(".", font=FONT_NORMAL)
=======
    """Configura ttkbootstrap para un look moderno, curvo y espaciado"""
    style = tb.Style(theme="darkly")
    f = calcular_factor_escala_total()

    # 1. Configuración Global para widgets TTK (Etiquetas, Botones TTK, etc.)
    style.configure(".", font=FONT_NORMAL)
    
    # 2. Tablas (Treeview): Filas más altas y look minimalista
>>>>>>> 5624bafd76b7a2dbd826bb79ea62adb8f35b241e
    style.configure("Treeview", 
                    font=FONT_NORMAL, 
                    rowheight=int(40 * f), 
                    relief="flat",
<<<<<<< HEAD
                    borderwidth=0,
                    background=BG_CARD,
                    fieldbackground=BG_CARD,
                    foreground=TEXT_PRIMARY)
    style.map("Treeview",
              background=[("selected", ACCENT)],
              foreground=[("selected", TEXT_PRIMARY)])
    style.configure("Treeview.Heading", 
                    font=FONT_LABEL, 
                    padding=[10, 12],
                    background=TABLE_HEADER,
                    foreground=TEXT_PRIMARY)
    
    style.layout("Treeview", [('Treeview.treearea', {'sticky': 'nswe'})])

    style.configure("TNotebook", tabmargins=[2, 5, 2, 0], borderwidth=0)
=======
                    borderwidth=0)
    style.configure("Treeview.Heading", 
                    font=FONT_LABEL, 
                    padding=[10, 12],
                    background=BG_CARD)
    
    style.layout("Treeview", [('Treeview.treearea', {'sticky': 'nswe'})])

    # 3. Notebook (Pestañas): Efecto redondeado mediante padding y márgenes
    style.configure("TNotebook", tabmargins=[2, 5, 2, 0], borderwidth=0)
    
>>>>>>> 5624bafd76b7a2dbd826bb79ea62adb8f35b241e
    style.configure("TNotebook.Tab", 
                    font=FONT_LABEL, 
                    padding=[max(12, int(15 * f)), max(8, int(12 * f))], 
                    width=max(90, int(110 * f)), 
                    anchor="center",
                    relief="flat")

<<<<<<< HEAD
    button_padding = [max(16, int(20 * f)), max(8, int(10 * f))]
    style.configure("primary.TButton",
                    font=FONT_LABEL,
                    padding=button_padding,
                    background=ACCENT,
                    foreground=TEXT_PRIMARY)
    style.map("primary.TButton",
              background=[("disabled", BG_INPUT), ("pressed", "#2D4B68"), ("active", "#456E94")],
              foreground=[("disabled", TEXT_SECONDARY)])
=======
    # 4. Botones TTK: Forzamos un aspecto más curvo aumentando el padding interno
    style.configure("TButton", font=FONT_LABEL, padding=[max(16, int(20 * f)), max(8, int(10 * f))])
    style.configure("Outline.TButton", font=FONT_LABEL, padding=[max(16, int(20 * f)), max(8, int(10 * f))])
>>>>>>> 5624bafd76b7a2dbd826bb79ea62adb8f35b241e
    
    return style

# ==========================================
# FUNCIONES DE ESTILO PARA WIDGETS CLÁSICOS
# ==========================================

def estilo_entrada():
    """SOLUCIÓN AL ERROR: Esta función es la que tus módulos están buscando """
    return {
        "bg": BG_INPUT,
        "fg": TEXT_PRIMARY,
        "font": FONT_INPUT,
        "bd": 0,
<<<<<<< HEAD
        "insertbackground": TEXT_PRIMARY,
        "highlightthickness": 1,
        "highlightbackground": BG_INPUT,
=======
        "insertbackground": "white",
        "highlightthickness": 1,
        "highlightbackground": "#475569",
>>>>>>> 5624bafd76b7a2dbd826bb79ea62adb8f35b241e
        "highlightcolor": ACCENT,
        "relief": "flat",
        "justify": "center"
    }

<<<<<<< HEAD
def estilo_boton(color=ACCENT):
=======
def estilo_boton(color=BG_CARD):
>>>>>>> 5624bafd76b7a2dbd826bb79ea62adb8f35b241e
    """Estilo moderno y plano para botones de Tkinter en todo el programa"""
    return {
        "bg": color,
        "fg": "white",
        "font": FONT_LABEL,
        "bd": 0,
        "padx": 30,
        "pady": 5,
        "cursor": "hand2",
        "activebackground": ACCENT,
        "activeforeground": "white",
        "relief": "flat"
    }

<<<<<<< HEAD
get_btn_style = estilo_boton
=======
get_btn_style = estilo_boton # Alias para compatibilidad

def aplicar_hover(widget, color_in=ACCENT, color_out=BG_CARD):
    pass
>>>>>>> 5624bafd76b7a2dbd826bb79ea62adb8f35b241e

def aplicar_estilo_ventana(ventana):
    ventana.configure(bg=BG_MAIN)
    
