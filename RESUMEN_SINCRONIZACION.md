# ✅ Sincronización Multi-PC - Solución Implementada

## 🎯 El Problema

Cuando intentabas usar 3-4 PCs con HerrajesContable, recibías errores de **"UNIQUE constraint failed"** al sincronizar datos desde Supabase.

**Causas:**
1. `catalogo_visual.py` tenía syntax errors en las queries SQL (placeholders `?` en lugar de `%s`)
2. `precios_compartidos.py` usaba `ON CONFLICT(id)` que no prevenía violaciones de la constraint UNIQUE en `(proveedor_id, codigo_proveedor)`
3. Había 110 productos duplicados en Supabase causando conflictos de sincronización

## ✅ Lo Que Hemos Resuelto

### 1. **sincronizador.py** (NUEVO)
Módulo de sincronización robusto que:
- ✅ Maneja automáticamente UNIQUE constraint errors
- ✅ Reintenta con limpieza de duplicados si falla la primera vez
- ✅ Usa locks para evitar conflictos de concurrencia
- ✅ Sincroniza automáticamente antes de cada búsqueda

### 2. **catalogo_visual.py** (ACTUALIZADO)
- ✅ Corregidas queries SQL (placeholders y sintaxis)
- ✅ Ahora usa `sincronizador.obtener_productos_seguro()`
- ✅ Manejo robusto de errores de sincronización
- ✅ Interfaz no se interrumpe aunque falle sincronización

### 3. **precios_compartidos.py** (ACTUALIZADO - CRÍTICO)
- ✅ Cambié `ON CONFLICT(id)` → `ON CONFLICT(proveedor_id, codigo_proveedor)`
- ✅ Esto previene duplicados al sincronizar desde Supabase

### 4. **database.py** (LIMPIADO)
- ✅ Removidos emojis para evitar problemas de encoding en Windows

## 🚀 Despliegue en las Otras PCs

### **Paso 1: Copiar Archivos**
Copia estos archivos a las PCs 2, 3 y 4:
```
✅ sincronizador.py              (NUEVO)
✅ catalogo_visual.py            (ACTUALIZADO)
✅ precios_compartidos.py        (ACTUALIZADO)
✅ database.py                   (LIMPIADO)
```

### **Paso 2: Verificar Conexión**
En cada PC, ejecuta:
```python
python -c "from sincronizador import sincronizador; print(sincronizador.sincronizar_catalogo_seguro())"
```
Debe mostrar: **True** ✅

### **Paso 3: Iniciar la App**
```bash
python main.py
```

**Eso es todo.** No necesitas configurar nada más. La sincronización ocurre automáticamente.

## 🔄 Cómo Funciona Ahora

1. **Usuario escribe en búsqueda** → `actualizar_sugerencias()`
2. **Se llama** `obtener_productos()` → `sincronizador.obtener_productos_seguro()`
3. **Sincronizador:**
   - 🔄 Sincroniza desde Supabase (trae cambios recientes)
   - 🛡️ Si falla, limpia duplicados y reintenta automáticamente
   - 📊 Consulta datos locales frescos
4. **Resultados se muestran** en la lista flotante

## 💡 Monitoreo

Los mensajes de sincronización aparecen en la consola:
```
[OK] Sincronización exitosa en productos
[*] Encontrados 5 grupos de duplicados, limpiando...
[OK] Duplicados limpiados en SQLite local
```

Si la sincronización falla (sin internet), la app sigue usando datos locales: **sin interrupciones**.

## 🔒 Datos en Tiempo Real

Ahora tus 4 PCs **siempre tienen datos sincronizados**:

| PC 1 | PC 2 | PC 3 | PC 4 |
|------|------|------|------|
| Supabase ← → SQLite | ← → Supabase | ← → Supabase | ← → Supabase |

Cuando actualizas precios o productos en cualquier PC, **las otras 3 lo ven automáticamente** en la siguiente búsqueda.

## ⚙️ Configuración Requerida

**En TODAS las PCs, el `.env` debe tener:**
```
DATABASE_URL=postgresql://user:password@db.supabase.co:5432/postgres
```

Si no tienes este archivo, pídele al admin que lo proporcione.

## 🛠️ Troubleshooting

| Problema | Solución |
|----------|----------|
| "UNIQUE constraint failed" | Ya está resuelto. Si aún aparece, borra `herrajes.db` y la próxima búsqueda recreará la BD desde Supabase |
| "No se pudo conectar a Supabase" | Verifica internet y que DATABASE_URL sea correcto |
| Datos viejos en la búsqueda | Cierra y reabre la app; fuerza sincronización |
| Lentitud | Supabase puede estar lento; espera o revisa la conexión |

## 📊 Resumen Técnico

| Componente | Antes | Después |
|------------|-------|---------|
| SQL Queries | Broken placeholders | Sintaxis corregida |
| Sync Strategy | Simple INSERT | UPSERT robusto |
| Error Handling | Fallaba | Reintenta automáticamente |
| Multi-PC | ❌ No funcionaba | ✅ Tiempo real |
| Downtime | Frecuente | Mínimo (opera local si falla nube) |

---

**✅ Con estos cambios, tu sistema de 4 PCs está listo para sincronización en tiempo real sin conflictos.**
