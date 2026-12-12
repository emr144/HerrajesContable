# 🚀 INSTRUCCIONES: Despliegue en las Otras 3 PCs

> **Estado:** Todo está listo. Sincronización multi-PC sin "UNIQUE constraint failed" ✅

## Cambios Realizados

✅ **sincronizador.py** (8.7 KB) - NUEVO
- Módulo de sincronización robusto entre Supabase y SQLite local
- Maneja automáticamente duplicados y conflictos

✅ **catalogo_visual.py** (5.91 KB) - ACTUALIZADO
- Corregidas queries SQL (placeholders y sintaxis)
- Ahora usa sincronizador.obtener_productos_seguro()

✅ **precios_compartidos.py** (36.29 KB) - ACTUALIZADO (CRÍTICO)
- Cambié ON CONFLICT(id) → ON CONFLICT(proveedor_id, codigo_proveedor)
- Esto previene duplicados al sincronizar

✅ **database.py** (11.43 KB) - LIMPIADO
- Removidos emojis para evitar problemas de encoding en Windows

---

## 📋 Paso a Paso para Desplegar

### **En PC 1 (esta que estás usando ahora):**
```bash
cd C:\Users\herra\HerrajesContable
python desplegar.py
# Debe mostrar: ✅ DESPLIEGUE COMPLETADO EXITOSAMENTE
```

### **En PC 2, PC 3 y PC 4:**

**1. Copiar archivos:**
   - Copia estos 4 archivos desde PC 1:
     - `sincronizador.py` ⭐ NUEVO
     - `catalogo_visual.py`
     - `precios_compartidos.py`
     - `database.py`

**2. Pegar en la carpeta de HerrajesContable en cada PC**

**3. Ejecutar despliegue:**
   ```bash
   cd C:\Users\herra\HerrajesContable
   python desplegar.py
   ```
   Debe mostrar: ✅ DESPLIEGUE COMPLETADO EXITOSAMENTE

**4. Iniciar la app:**
   ```bash
   python main.py
   ```

---

## ✅ Verificación

Después de desplegar, prueba en cualquier PC:

```python
python -c "
from sincronizador import sincronizador
result = sincronizador.sincronizar_catalogo_seguro()
print('Sincronización OK' if result else 'Falló')
"
```

Debe mostrar: **Sincronización OK**

---

## 🔄 Cómo Funciona la Sincronización

Cuando un usuario busca un producto:

1. **catalogo_visual.py** llama → `sincronizador.obtener_productos_seguro(filtro)`
2. **sincronizador.py:**
   - Conecta a Supabase
   - Descarga cambios desde la nube
   - Actualiza SQLite local usando UPSERT (sin duplicados)
   - Consulta la BD local limpia
   - Retorna resultados
3. **catalogo_visual.py** muestra resultados

**Si algo falla en Supabase:**
- El sincronizador intenta limpiar duplicados automáticamente
- Si sigue fallando, usa datos locales (sin interrupciones)
- Se muestra advertencia en consola

---

## 🎯 Resultado Final

| PC | Estado | Datos | Sincronización |
|----|--------|-------|-----------------|
| 1 | ✅ Listo | Desde Supabase | Automática |
| 2 | 📋 Por desplegar | Mismo que PC 1 | Automática |
| 3 | 📋 Por desplegar | Mismo que PC 1 y 2 | Automática |
| 4 | 📋 Por desplegar | Mismo que PC 1, 2 y 3 | Automática |

**Una vez que despliegues en las 4 PCs:** 
- Todas tienen datos actualizados en tiempo real
- Cambios en una PC se ven en las otras automáticamente
- Sin errores de duplicados UNIQUE constraint

---

## 🆘 Si Algo Falla

### Error: "UNIQUE constraint failed" (ya no debería ocurrir)
```bash
python -c "
import database
conn = database.conectar()
cursor = conn.cursor()
cursor.execute('DELETE FROM productos WHERE id NOT IN (SELECT MAX(id) FROM productos GROUP BY proveedor_id, codigo_proveedor)')
conn.commit()
conn.close()
print('BD limpiada')
"
```

### Error: "No se pudo conectar a Supabase"
- Verifica que tengas `.env` con DATABASE_URL válida
- Verifica conectividad a internet
- La app seguirá funcionando con datos locales

### Error: "ModuleNotFoundError: No module named 'sincronizador'"
- Verifica que `sincronizador.py` esté en la misma carpeta que `main.py`
- Si no, cópialo desde PC 1

---

## 📞 Resumen

**Antes:**
- ❌ "UNIQUE constraint failed" al sincronizar
- ❌ Datos desincronizados entre PCs
- ❌ Lentitud y fallos frecuentes

**Ahora:**
- ✅ Sincronización automática sin errores
- ✅ Datos actualizados en tiempo real
- ✅ Funciona incluso sin internet (usa caché local)

---

**¿Listo?** Ejecuta `python desplegar.py` y ¡que disfrutes de tu sistema sincronizado! 🎉
