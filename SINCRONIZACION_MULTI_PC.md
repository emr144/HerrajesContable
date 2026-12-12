# 🔄 Sincronización Multi-PC en Tiempo Real

**Para mantener HerrajesContable sincronizado entre 3-4 PCs con datos en tiempo real desde Supabase.**

## 🎯 Cómo Funciona Ahora

1. **Sincronizador Robusto** (`sincronizador.py`)
   - Maneja automáticamente UNIQUE constraint errors
   - Reintenta con limpieza de duplicados si falla
   - Usa locks para evitar conflictos de concurrencia
   - Sincroniza antes de cada búsqueda

2. **Estrategia de Conflictos**
   - `ON CONFLICT DO UPDATE` en SQLite (ya estaba en `precios_compartidos.py`)
   - Limpieza automática de duplicados si falla la sincronización
   - `DISTINCT` en las queries para evitar repeticiones

3. **Mejoras en `catalogo_visual.py`**
   - Usa `sincronizador.obtener_productos_seguro()` en lugar de queries directas
   - Manejo de errores sin interrumpir la interfaz
   - Sincronización automática antes de mostrar resultados

## 📋 Requisitos Previos

Asegúrate de que en **TODAS las PCs** tengas:

```
✅ Python 3.8+
✅ .env con DATABASE_URL válida de Supabase
✅ herrajes.db en la carpeta del programa (se crea automáticamente)
✅ Mismo código fuente (sincronizador.py, catalogo_visual.py, etc.)
```

## 🚀 Despliegue en las PCs

### PC 1, 2, 3, 4: Pasos Idénticos

1. **Actualizar archivos:**
   ```bash
   # Copiar estos archivos nuevos/actualizados:
   - sincronizador.py          (NUEVO)
   - catalogo_visual.py        (ACTUALIZADO)
   - database.py               (SIN CAMBIOS, pero verificar)
   - precios_compartidos.py    (SIN CAMBIOS)
   ```

2. **Verificar .env:**
   ```
   DATABASE_URL=postgresql://user:password@db.supabase.co:5432/postgres
   ```

3. **Probar sincronización:**
   ```python
   python -c "from sincronizador import sincronizador; print(sincronizador.sincronizar_catalogo_seguro())"
   # Debe mostrar: True (o "✅ Duplicados limpiados" si necesitó limpieza)
   ```

4. **Iniciar la app:**
   ```bash
   python main.py
   ```

## ⚠️ Si Aún Tienes "UNIQUE constraint failed"

### 1. **Limpieza Manual (Una sola vez)**

En **UNA sola PC**, ejecuta:

```python
import database

conn = database.conectar()
cursor = conn.cursor()

# Limpiar duplicados en proveedores
cursor.execute("""
    DELETE FROM proveedores 
    WHERE id NOT IN (
        SELECT MIN(id) FROM proveedores 
        GROUP BY nombre
    )
""")

# Limpiar duplicados en productos
cursor.execute("""
    DELETE FROM productos 
    WHERE id NOT IN (
        SELECT MAX(id) FROM productos 
        GROUP BY proveedor_id, codigo_proveedor
    )
""")

conn.commit()
print("✅ Duplicados limpiados")
conn.close()

# Luego resincronizar desde cero
import precios_compartidos
precios_compartidos.inicializar()
```

### 2. **Propagar a las Otras PCs**

Una vez que la PC 1 esté limpia:
1. Las otras PCs detectarán automáticamente cambios en Supabase
2. La próxima búsqueda dispará `sincronizar_catalogo()` que traerá datos limpios

### 3. **Verificación**

```python
import database

conn = database.conectar()
cursor = conn.cursor()

# Contar duplicados
cursor.execute("""
    SELECT proveedor_id, codigo_proveedor, COUNT(*) as duplicados
    FROM productos
    GROUP BY proveedor_id, codigo_proveedor
    HAVING COUNT(*) > 1
""")

duplicados = cursor.fetchall()
if duplicados:
    print(f"⚠️ Todavía hay duplicados: {duplicados}")
else:
    print("✅ Sin duplicados")

conn.close()
```

## 🔍 Monitoreo

### Ver última sincronización:
```python
from sincronizador import sincronizador
print(sincronizador.ultima_sincronizacion)
```

### Ver logs de sincronización:
Los mensajes de estado aparecen en consola:
- `✅ Sincronización exitosa en productos`
- `✅ Duplicados limpiados`
- `❌ Error en sincronización: ...`

## 🎯 Flujo Normal de Uso

1. **Usuario escribe en búsqueda** → `actualizar_sugerencias()`
2. **Se llama** `obtener_productos()` → `sincronizador.obtener_productos_seguro()`
3. **Sincronizador:**
   - 🔄 Sincroniza desde Supabase
   - 🛡️ Si falla, limpia duplicados y reintenta
   - 📊 Consulta datos locales frescos
4. **Resultados se muestran** en la lista flotante

## 💡 Tips para Evitar Problemas

- **No ejecutes múltiples instancias del programa en la misma PC** (conflictos de BD)
- **Mantén el .env actualizado** con la misma DATABASE_URL en todas las PCs
- **Revisa que Supabase esté disponible** (prueba: `psql postgresql://...` en terminal)
- **Si cambias datos en Supabase directamente**, la próxima búsqueda traerá cambios automáticamente

## 📞 Troubleshooting

| Problema | Solución |
|----------|----------|
| "UNIQUE constraint failed" | Ejecutar limpieza manual (ver arriba) |
| "No se pudo conectar a Supabase" | Verificar DATABASE_URL y conectividad |
| Datos viejos en la búsqueda | Forzar sincronización: `sincronizador.sincronizar_catalogo_seguro(force=True)` |
| Lentitud en búsquedas | Supabase puede estar lento; revisar red |

---

✅ **Con esto, 4 PCs pueden trabajar con datos en tiempo real sin conflictos de sincronización.**
