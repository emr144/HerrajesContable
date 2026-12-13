import sys
import os
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import pandas as pd
import styles as st
from database import db
import database
import precios_compartidos

def _leer_numero(texto, nombre):
    """Convierte texto a número aceptando coma decimal, espacios y símbolos % o $."""
    limpio = texto.strip().replace('%', '').replace('$', '').replace(' ', '').replace(',', '.')
    try:
        return float(limpio)
    except ValueError:
        raise ValueError(f"{nombre}: '{texto}' no es un número válido.")

def _ejecutar_importacion(proveedor_id, archivo_excel, numero_lista, fecha_lista, descuento_prov=None, incremento_prov=None, margen_defecto=1.6):
    """Lógica de procesamiento de archivo y carga a la nube."""
    if not os.path.exists(archivo_excel):
        return f"❌ ERROR: No se encuentra el archivo '{archivo_excel}'"

    try:
        try:
            df = pd.read_excel(archivo_excel)
        except PermissionError:
            # Archivo abierto en Excel o bloqueado: se intenta leer una copia temporal
            import shutil, tempfile
            copia = os.path.join(tempfile.gettempdir(), "importar_lista_tmp.xlsx")
            try:
                shutil.copyfile(archivo_excel, copia)
                df = pd.read_excel(copia)
            except PermissionError:
                return ("❌ ERROR: Sin permiso para leer el Excel (Errno 13).\n"
                        "Cerrá el archivo en Excel o copialo a otra carpeta (ej. Escritorio) y volvé a seleccionarlo.")
            finally:
                if os.path.exists(copia):
                    try: os.remove(copia)
                    except OSError: pass
        df.columns = df.columns.astype(str).str.lower().str.strip()
        
        mapeo = {'código': 'codigo', 'codigo': 'codigo', 'descripción': 'descripcion', 
                 'descripcion': 'descripcion', 'costo base': 'costo', 'costo': 'costo', 'precio': 'costo'}
        df.rename(columns=mapeo, inplace=True)
        
        for col in ['codigo', 'descripcion', 'costo']:
            if col not in df.columns:
                return f"❌ ERROR: Columna '{col}' no encontrada en el Excel."
        
        productos_a_procesar = []
        for _, fila in df.iterrows():
            cod = str(fila.get('codigo', '')).strip()
            if not cod or cod == 'nan': continue
            
            try:
                prec = float(fila.get('costo', 0.0))
            except:
                prec = 0.0
            
            productos_a_procesar.append({
                "proveedor_id": proveedor_id,
                "codigo_proveedor": cod,
                "descripcion": str(fila.get('descripcion', '')).strip(),
                "costo_base": prec,
                "coeficiente_ganancia": margen_defecto,
                "estado": 'ACTIVO',
                "numero_lista": numero_lista,
                "fecha_lista": fecha_lista,
                "ultima_actualizacion": pd.Timestamp.now().strftime('%Y-%m-%d')
            })
            
        cantidad = precios_compartidos.importar_lista_proveedor(
            proveedor_id,
            productos_a_procesar,
            numero_lista,
            fecha_lista,
            descuento_prov,
            incremento_prov,
            margen_defecto,
        )

        return f"✨ Importación compartida exitosa.\nSe procesaron {cantidad} productos."

    except Exception as e:
        return f"❌ Error en el proceso: {e}"

def montar_interfaz(parent):
    def cargar_proveedores():
        try:
            precios_compartidos.sincronizar_catalogo()
            resp = db.table("proveedores").select("id, nombre").order("nombre").execute()
            nombres = [p['nombre'] for p in resp.data]
            ventana.proveedor_map = {p['nombre']: p['id'] for p in resp.data}
            combo_proveedores['values'] = nombres
        except Exception as e:
            messagebox.showerror("Error", f"No se pudieron cargar proveedores compartidos.\n\n{e}")

    def cargar_valores_proveedor(_=None):
        """Muestra los valores guardados del proveedor para no pisarlos con los por defecto."""
        ventana.proveedor_cargado_id = None
        pid = ventana.proveedor_map.get(combo_proveedores.get())
        if not pid: return
        try:
            precios_compartidos.sincronizar_catalogo()
        except Exception as e:
            messagebox.showerror("Error", f"No se pudieron cargar los valores del proveedor.\n\n{e}")
            return
        conn = database.conectar()
        try:
            r = conn.execute("SELECT descuento_global, incremento_global FROM proveedores WHERE id = ?", (pid,)).fetchone()
            c = conn.execute("SELECT coeficiente_ganancia FROM productos WHERE proveedor_id = ? "
                             "ORDER BY (estado = 'ACTIVO') DESC LIMIT 1", (pid,)).fetchone()
        finally:
            conn.close()
        if r is None:
            messagebox.showerror("Error", "El proveedor seleccionado ya no existe.")
            return
        for ent, val in ((entry_desc, (r[0] or 0) * 100 if r else 0), (entry_inc, (r[1] or 0) * 100 if r else 0),
                         (entry_coef, c[0] if c else 1.6)):
            ent.delete(0, tk.END)
            ent.insert(0, f"{val:g}")
        for ent in (entry_desc_adicional, entry_inc_adicional):
            ent.delete(0, tk.END)
            ent.insert(0, "0")
        ventana.proveedor_cargado_id = pid

    def seleccionar_archivo():
        path = filedialog.askopenfilename(filetypes=[("Archivos Excel", "*.xlsx")])
        if path:
            ruta_archivo.set(path)
            label_archivo.config(text=os.path.basename(path))

    def actualizar_solo_coeficientes():
        """Actualiza coeficientes en la base compartida y sincroniza la copia local."""
        prov = combo_proveedores.get()
        if not prov:
            messagebox.showwarning("Atención", "Seleccione un proveedor primero.")
            return
        
        proveedor_id = ventana.proveedor_map.get(prov)
        if proveedor_id is None or proveedor_id != ventana.proveedor_cargado_id:
            messagebox.showerror("Error", "Vuelva a seleccionar el proveedor para cargar sus valores.")
            return
        
        try:
            desc = _leer_numero(entry_desc_adicional.get(), "Descuento adicional") / 100
            inc = _leer_numero(entry_inc_adicional.get(), "Incremento adicional") / 100
            coef = _leer_numero(entry_coef.get(), "Coeficiente")
        except ValueError as e:
            messagebox.showerror("Error", str(e))
            return

        confirmar = messagebox.askyesno(
            "Confirmar",
            f"¿Aplicar a {prov} un descuento adicional de {desc * 100:g}% y "
            f"un incremento adicional de {inc * 100:g}% sobre los precios actuales?\n\n"
            f"El coeficiente {coef:g} se aplicará a todos sus productos activos.",
        )
        if not confirmar: return

        try:
            actualizados = precios_compartidos.actualizar_parametros_proveedor(
                proveedor_id, desc, inc, coef
            )

            messagebox.showinfo(
                "Éxito",
                f"Se acumularon los porcentajes y se actualizaron los coeficientes de {prov} "
                f"en Supabase ({actualizados} productos).",
            )
            cargar_valores_proveedor()
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo actualizar: {e}")

    def deshacer():
        """Revierte la última importación o cambio de coeficientes (compartido en todas las PCs)."""
        try:
            tipos = ("supplier", "supplier_coefficients")
            ultimo = next((r for r in precios_compartidos.obtener_historial()
                           if r[2] in tipos and r[5] is None), None)
            if ultimo is None:
                messagebox.showinfo("Deshacer", "No hay actualizaciones para deshacer.")
                return
            if not messagebox.askyesno(
                "Deshacer",
                f"¿Deshacer la última actualización?\n\n{ultimo[4]}\n"
                f"Fecha: {ultimo[1]:%Y-%m-%d %H:%M}\n\n"
                "Se restaurarán los valores anteriores en todas las PCs."):
                return
            precios_compartidos.deshacer_movimiento(ultimo[0])
            cargar_valores_proveedor()
            messagebox.showinfo("Deshacer", "Actualización deshecha.")
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo deshacer: {e}")

    def iniciar():
        prov = combo_proveedores.get()
        arch = ruta_archivo.get()
        if not prov or not arch:
            messagebox.showwarning("Atención", "Seleccione proveedor y archivo.")
            return
        proveedor_id = ventana.proveedor_map.get(prov)
        if proveedor_id is None or proveedor_id != ventana.proveedor_cargado_id:
            messagebox.showerror("Error", "Vuelva a seleccionar el proveedor para cargar sus valores.")
            return
        
        try:
            f_db = pd.to_datetime(entry_fecha.get().strip(), dayfirst=True).strftime('%Y-%m-%d')
            d = _leer_numero(entry_desc.get(), "Descuento") / 100
            i = _leer_numero(entry_inc.get(), "Incremento") / 100
            c = _leer_numero(entry_coef.get(), "Coeficiente")
        except Exception as e:
            messagebox.showerror("Error", f"Revise los campos numéricos y la fecha.\n\n{e}")
            return

        btn_importar.config(state="disabled", text="Sincronizando...")
        ventana.update_idletasks()
        
        res = _ejecutar_importacion(proveedor_id, arch, entry_num.get(), f_db, d, i, c)
        
        if res.startswith("❌"):
            messagebox.showerror("Error de importación", res)
        else:
            messagebox.showinfo("Resultado", res)
        btn_importar.config(state="normal", text="🚀 Iniciar Importación")

    ventana = tk.Frame(parent, bg=st.BG_MAIN, padx=30, pady=20)
    ventana.refrescar_contenido = cargar_proveedores
    ventana.proveedor_cargado_id = None

    tk.Label(ventana, text="Sincronización de Precios", font=st.FONT_TITLE, bg=st.BG_MAIN, fg=st.TEXT_PRIMARY).pack(pady=10)
    
    combo_proveedores = ttk.Combobox(ventana, font=st.FONT_INPUT, state="readonly")
    combo_proveedores.pack(fill="x", pady=5)
    combo_proveedores.bind("<<ComboboxSelected>>", cargar_valores_proveedor)

    datos_lista = tk.Frame(ventana, bg=st.BG_CARD, padx=15, pady=10)
    datos_lista.pack(fill="x", pady=(10, 5))

    tk.Label(datos_lista, text="N° Lista:", bg=st.BG_CARD, fg="white").grid(row=0, column=0, sticky="w")
    entry_num = tk.Entry(datos_lista, **st.estilo_entrada()); entry_num.grid(row=0, column=1, pady=2)

    tk.Label(datos_lista, text="Fecha:", bg=st.BG_CARD, fg="white").grid(row=1, column=0, sticky="w")
    entry_fecha = tk.Entry(datos_lista, **st.estilo_entrada()); entry_fecha.grid(row=1, column=1, pady=2)
    entry_fecha.insert(0, pd.Timestamp.now().strftime('%d-%m-%Y'))

    tk.Label(datos_lista, text="Coeficiente (para ambas acciones):", bg=st.BG_CARD, fg="white").grid(row=2, column=0, sticky="w")
    entry_coef = tk.Entry(datos_lista, **st.estilo_entrada()); entry_coef.grid(row=2, column=1, pady=2); entry_coef.insert(0, "1.6")
    datos_lista.columnconfigure(1, weight=1)

    ruta_archivo = tk.StringVar()
    bloque_excel = tk.LabelFrame(
        ventana, text="IMPORTAR EXCEL — reemplaza los porcentajes actuales",
        bg=st.BG_CARD, fg="white", padx=12, pady=8,
    )
    bloque_excel.pack(fill="x", pady=5)

    tk.Label(bloque_excel, text="Descuento para importar %:", bg=st.BG_CARD, fg="white").grid(row=0, column=0, sticky="w")
    entry_desc = tk.Entry(bloque_excel, **st.estilo_entrada()); entry_desc.grid(row=0, column=1, pady=2); entry_desc.insert(0, "0")

    tk.Label(bloque_excel, text="Incremento para importar %:", bg=st.BG_CARD, fg="white").grid(row=1, column=0, sticky="w")
    entry_inc = tk.Entry(bloque_excel, **st.estilo_entrada()); entry_inc.grid(row=1, column=1, pady=2); entry_inc.insert(0, "0")

    btn_file = tk.Button(
        bloque_excel, text="📂 Seleccionar Excel", command=seleccionar_archivo,
        **st.estilo_boton(st.ACCENT),
    )
    btn_file.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(6, 2))
    label_archivo = tk.Label(bloque_excel, text="Ningún archivo seleccionado", bg=st.BG_CARD, fg="gray")
    label_archivo.grid(row=3, column=0, columnspan=2, pady=2)
    btn_importar = tk.Button(
        bloque_excel, text="🚀 Importar lista desde Excel", command=iniciar,
        **st.estilo_boton(),
    )
    btn_importar.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(5, 0))
    bloque_excel.columnconfigure(1, weight=1)

    bloque_sin_excel = tk.LabelFrame(
        ventana, text="AJUSTAR PRECIOS SIN EXCEL — acumula sobre los valores actuales",
        bg=st.BG_CARD, fg="white", padx=12, pady=8,
    )
    bloque_sin_excel.pack(fill="x", pady=5)
    tk.Label(
        bloque_sin_excel,
        text="Ingresá la variación adicional aquí; no uses los campos del bloque Excel.",
        bg=st.BG_CARD, fg="white", anchor="w",
    ).grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 4))

    tk.Label(bloque_sin_excel, text="Descuento adicional %:", bg=st.BG_CARD, fg="white").grid(row=1, column=0, sticky="w")
    entry_desc_adicional = tk.Entry(bloque_sin_excel, **st.estilo_entrada()); entry_desc_adicional.grid(row=1, column=1, pady=2); entry_desc_adicional.insert(0, "0")

    tk.Label(bloque_sin_excel, text="Incremento adicional %:", bg=st.BG_CARD, fg="white").grid(row=2, column=0, sticky="w")
    entry_inc_adicional = tk.Entry(bloque_sin_excel, **st.estilo_entrada()); entry_inc_adicional.grid(row=2, column=1, pady=2); entry_inc_adicional.insert(0, "0")

    btn_solo_coef = tk.Button(
        bloque_sin_excel, text="⚡ Aplicar variaciones y coeficiente SIN EXCEL",
        command=actualizar_solo_coeficientes, **st.estilo_boton(st.ACCENT),
    )
    btn_solo_coef.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(7, 0))
    bloque_sin_excel.columnconfigure(1, weight=1)

    btn_deshacer = tk.Button(ventana, text="↩ Deshacer última actualización", command=deshacer, **st.estilo_boton(st.RED_ERROR))
    btn_deshacer.pack(fill="x", pady=5)

    cargar_proveedores()
    return ventana