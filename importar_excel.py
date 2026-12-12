import sys
import os
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import pandas as pd
import styles as st
import sqlite3
import json
import database
from database import db 

def _conexion():
    return sqlite3.connect(database.obtener_ruta_bd(), timeout=30)

def _asegurar_historial(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS actualizaciones_historial (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        proveedor_id INTEGER NOT NULL,
        fecha TEXT DEFAULT CURRENT_TIMESTAMP,
        descripcion TEXT,
        snapshot TEXT NOT NULL,
        deshecha INTEGER DEFAULT 0)""")

def guardar_snapshot(proveedor_id, descripcion):
    """Guarda el estado actual del proveedor y sus productos para poder deshacer. Devuelve el id."""
    conn = _conexion()
    try:
        _asegurar_historial(conn)
        conn.row_factory = sqlite3.Row
        prov = conn.execute("SELECT * FROM proveedores WHERE id = ?", (proveedor_id,)).fetchone()
        prods = conn.execute("SELECT * FROM productos WHERE proveedor_id = ?", (proveedor_id,)).fetchall()
        snap = {"proveedor": dict(prov) if prov else None, "productos": [dict(p) for p in prods]}
        cur = conn.execute(
            "INSERT INTO actualizaciones_historial (proveedor_id, descripcion, snapshot) VALUES (?, ?, ?)",
            (proveedor_id, descripcion, json.dumps(snap)))
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()

def descartar_snapshot(snapshot_id):
    conn = _conexion()
    try:
        conn.execute("DELETE FROM actualizaciones_historial WHERE id = ?", (snapshot_id,))
        conn.commit()
    finally:
        conn.close()

def ultima_actualizacion():
    conn = _conexion()
    try:
        _asegurar_historial(conn)
        return conn.execute("""SELECT h.id, h.fecha, h.descripcion, p.nombre FROM actualizaciones_historial h
            LEFT JOIN proveedores p ON p.id = h.proveedor_id
            WHERE h.deshecha = 0 ORDER BY h.id DESC LIMIT 1""").fetchone()
    finally:
        conn.close()

def deshacer_ultima_actualizacion():
    """Restaura proveedor y productos al estado previo a la última actualización. Devuelve texto o lanza excepción."""
    conn = _conexion()
    try:
        _asegurar_historial(conn)
        row = conn.execute("SELECT id, proveedor_id, snapshot FROM actualizaciones_historial "
                           "WHERE deshecha = 0 ORDER BY id DESC LIMIT 1").fetchone()
        if not row:
            return None
        hid, prov_id, raw = row
        snap = json.loads(raw)
        if snap["proveedor"]:
            sets = [k for k in snap["proveedor"] if k != "id"]
            conn.execute(f"UPDATE proveedores SET {', '.join(k + ' = ?' for k in sets)} WHERE id = ?",
                         [snap["proveedor"][k] for k in sets] + [prov_id])
        ids = [p["id"] for p in snap["productos"]]
        existentes = [r[0] for r in conn.execute("SELECT id FROM productos WHERE proveedor_id = ?", (prov_id,))]
        for pid in existentes:
            if pid not in ids:
                conn.execute("DELETE FROM productos WHERE id = ?", (pid,))
        for p in snap["productos"]:
            cols = list(p.keys())
            conn.execute(f"INSERT OR REPLACE INTO productos ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                         [p[c] for c in cols])
        conn.execute("UPDATE actualizaciones_historial SET deshecha = 1 WHERE id = ?", (hid,))
        conn.commit()
        return f"Se restauraron {len(snap['productos'])} productos."
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def _ejecutar_importacion(proveedor_id, archivo_excel, numero_lista, fecha_lista, descuento_prov=None, incremento_prov=None, margen_defecto=1.6):
    """Lógica de procesamiento de archivo y carga a la nube."""
    if not os.path.exists(archivo_excel):
        return f"❌ ERROR: No se encuentra el archivo '{archivo_excel}'"

    try:
        df = pd.read_excel(archivo_excel)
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
            
        snap_id = guardar_snapshot(proveedor_id, f"Importación de lista {numero_lista}")
        try:
            # 1. Actualizar datos del proveedor
            if db.ejecutar_consulta("""
                UPDATE proveedores SET descuento_global = %s, incremento_global = %s, 
                fecha_modif_coeficiente = CURRENT_DATE WHERE id = %s
            """, (descuento_prov, incremento_prov, proveedor_id)) is None:
                raise RuntimeError("No se pudo actualizar el proveedor (¿base de datos ocupada?)")

            # 2. Marcar historial como inactivo
            if db.ejecutar_consulta("UPDATE productos SET estado = 'INACTIVO' WHERE proveedor_id = %s", (proveedor_id,)) is None:
                raise RuntimeError("No se pudieron desactivar los productos anteriores")

            # 3. Cargar nuevos datos (UPSERT)
            db.table("productos").upsert(productos_a_procesar)
        except Exception:
            deshacer_ultima_actualizacion()
            raise

        return f"✨ Importación exitosa.\nSe procesaron {len(productos_a_procesar)} productos."

    except Exception as e:
        return f"❌ Error en el proceso: {e}"

def montar_interfaz(parent):
    def cargar_proveedores():
        try:
            resp = db.table("proveedores").select("id, nombre").order("nombre").execute()
            nombres = [p['nombre'] for p in resp.data]
            ventana.proveedor_map = {p['nombre']: p['id'] for p in resp.data}
            combo_proveedores['values'] = nombres
        except: pass

    def cargar_valores_proveedor(_=None):
        """Muestra los valores guardados del proveedor para no pisarlos con los por defecto."""
        pid = ventana.proveedor_map.get(combo_proveedores.get())
        if not pid: return
        conn = _conexion()
        try:
            r = conn.execute("SELECT descuento_global, incremento_global FROM proveedores WHERE id = ?", (pid,)).fetchone()
            c = conn.execute("SELECT coeficiente_ganancia FROM productos WHERE proveedor_id = ? "
                             "ORDER BY (estado = 'ACTIVO') DESC LIMIT 1", (pid,)).fetchone()
        finally:
            conn.close()
        for ent, val in ((entry_desc, (r[0] or 0) * 100 if r else 0), (entry_inc, (r[1] or 0) * 100 if r else 0),
                         (entry_coef, c[0] if c else 1.6)):
            ent.delete(0, tk.END)
            ent.insert(0, f"{val:g}")

    def seleccionar_archivo():
        path = filedialog.askopenfilename(filetypes=[("Archivos Excel", "*.xlsx")])
        if path:
            ruta_archivo.set(path)
            label_archivo.config(text=os.path.basename(path))

    def actualizar_solo_coeficientes():
        """Actualiza coeficientes en la nube sin requerir Excel."""
        prov = combo_proveedores.get()
        if not prov:
            messagebox.showwarning("Atención", "Seleccione un proveedor primero.")
            return
        
        proveedor_id = ventana.proveedor_map.get(prov)
        
        try:
            desc = float(entry_desc.get().replace(',','.')) / 100
            inc = float(entry_inc.get().replace(',','.')) / 100
            coef = float(entry_coef.get().replace(',','.'))
        except ValueError:
            messagebox.showerror("Error", "Los valores numéricos no son válidos.")
            return

        confirmar = messagebox.askyesno("Confirmar", f"¿Desea actualizar los coeficientes de {prov} y todos sus productos en la nube?")
        if not confirmar: return

        try:
            snap_id = guardar_snapshot(proveedor_id, f"Coeficientes (desc {desc*100:g}%, inc {inc*100:g}%, coef {coef:g})")
            # Una sola transacción: o se aplica todo o nada
            conn = _conexion()
            try:
                conn.execute("""
                    UPDATE proveedores SET descuento_global = ?, incremento_global = ?, 
                    fecha_modif_coeficiente = CURRENT_DATE WHERE id = ?
                """, (desc, inc, proveedor_id))
                conn.execute("UPDATE productos SET coeficiente_ganancia = ? WHERE proveedor_id = ?", (coef, proveedor_id))
                conn.commit()
            except Exception:
                conn.rollback()
                descartar_snapshot(snap_id)
                raise
            finally:
                conn.close()

            messagebox.showinfo("Éxito", f"Coeficientes de {prov} actualizados correctamente.")
            cargar_valores_proveedor()
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo actualizar: {e}")

    def deshacer():
        ult = ultima_actualizacion()
        if not ult:
            messagebox.showinfo("Deshacer", "No hay actualizaciones para deshacer.")
            return
        _, fecha, descripcion, nombre = ult
        if not messagebox.askyesno("Deshacer", f"¿Deshacer la última actualización?\n\nProveedor: {nombre}\n{descripcion}\nFecha: {fecha}"):
            return
        try:
            res = deshacer_ultima_actualizacion()
            messagebox.showinfo("Deshacer", f"Actualización deshecha. {res}")
            cargar_valores_proveedor()
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo deshacer: {e}")

    def iniciar():
        prov = combo_proveedores.get()
        arch = ruta_archivo.get()
        if not prov or not arch:
            messagebox.showwarning("Atención", "Seleccione proveedor y archivo.")
            return
        
        try:
            f_db = pd.to_datetime(entry_fecha.get(), dayfirst=True).strftime('%Y-%m-%d')
            d = float(entry_desc.get().replace(',','.')) / 100
            i = float(entry_inc.get().replace(',','.')) / 100
            c = float(entry_coef.get().replace(',','.'))
        except:
            messagebox.showerror("Error", "Revise los campos numéricos y la fecha.")
            return

        btn_importar.config(state="disabled", text="Sincronizando...")
        ventana.update_idletasks()
        
        res = _ejecutar_importacion(ventana.proveedor_map[prov], arch, entry_num.get(), f_db, d, i, c)
        
        messagebox.showinfo("Resultado", res)
        btn_importar.config(state="normal", text="🚀 Iniciar Importación")

    ventana = tk.Frame(parent, bg=st.BG_MAIN, padx=30, pady=20)
    ventana.refrescar_contenido = cargar_proveedores

    tk.Label(ventana, text="Sincronización de Precios", font=st.FONT_TITLE, bg=st.BG_MAIN, fg=st.TEXT_PRIMARY).pack(pady=10)
    
    combo_proveedores = ttk.Combobox(ventana, font=st.FONT_INPUT, state="readonly")
    combo_proveedores.pack(fill="x", pady=5)
    combo_proveedores.bind("<<ComboboxSelected>>", cargar_valores_proveedor)

    f = tk.Frame(ventana, bg=st.BG_CARD, padx=15, pady=15)
    f.pack(fill="x", pady=10)
    
    # Entradas
    tk.Label(f, text="N° Lista:", bg=st.BG_CARD, fg="white").grid(row=0, column=0, sticky="w")
    entry_num = tk.Entry(f, **st.estilo_entrada()); entry_num.grid(row=0, column=1, pady=2)
    
    tk.Label(f, text="Fecha:", bg=st.BG_CARD, fg="white").grid(row=1, column=0, sticky="w")
    entry_fecha = tk.Entry(f, **st.estilo_entrada()); entry_fecha.grid(row=1, column=1, pady=2)
    entry_fecha.insert(0, pd.Timestamp.now().strftime('%d-%m-%Y'))

    tk.Label(f, text="Descuento %:", bg=st.BG_CARD, fg="white").grid(row=2, column=0, sticky="w")
    entry_desc = tk.Entry(f, **st.estilo_entrada()); entry_desc.grid(row=2, column=1, pady=2); entry_desc.insert(0, "0")

    tk.Label(f, text="Incremento %:", bg=st.BG_CARD, fg="white").grid(row=3, column=0, sticky="w")
    entry_inc = tk.Entry(f, **st.estilo_entrada()); entry_inc.grid(row=3, column=1, pady=2); entry_inc.insert(0, "0")

    tk.Label(f, text="Coeficiente:", bg=st.BG_CARD, fg="white").grid(row=4, column=0, sticky="w")
    entry_coef = tk.Entry(f, **st.estilo_entrada()); entry_coef.grid(row=4, column=1, pady=2); entry_coef.insert(0, "1.6")

    f.columnconfigure(1, weight=1)

    # Selección de Archivo
    ruta_archivo = tk.StringVar()
    btn_file = tk.Button(ventana, text="📂 Seleccionar Excel", command=seleccionar_archivo, **st.estilo_boton(st.ACCENT))
    btn_file.pack(fill="x", pady=5)
    label_archivo = tk.Label(ventana, text="Ningún archivo seleccionado", bg=st.BG_MAIN, fg="gray")
    label_archivo.pack()

    # Botones de Acción
    btn_importar = tk.Button(ventana, text="🚀 Iniciar Importación Completa", command=iniciar, **st.estilo_boton())
    btn_importar.pack(fill="x", pady=(10, 5))

    btn_solo_coef = tk.Button(ventana, text="⚡ Actualizar Solo Coeficientes (Sin Excel)", command=actualizar_solo_coeficientes, **st.estilo_boton(st.ACCENT))
    btn_solo_coef.pack(fill="x", pady=5)

    btn_deshacer = tk.Button(ventana, text="↩ Deshacer última actualización", command=deshacer, **st.estilo_boton(st.ACCENT))
    btn_deshacer.pack(fill="x", pady=5)

    cargar_proveedores()
    return ventana