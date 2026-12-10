"""
Módulo de sincronización robusta entre múltiples PCs y Supabase.
Maneja conflictos de UNIQUE constraints y sincronización bidireccional.
"""

import database
import precios_compartidos
from datetime import datetime
import threading
import time


class SincronizadorRobusto:
    """Sincroniza datos entre Supabase y SQLite local sin conflictos UNIQUE."""
    
    def __init__(self):
        self.lock = threading.Lock()
        self.ultima_sincronizacion = None
    
    def sincronizar_catalogo_seguro(self, force=False):
        """
        Sincroniza el catálogo de Supabase a SQLite usando UPSERT.
        Maneja automáticamente duplicados y conflictos.
        """
        with self.lock:
            try:
                # Primero, limpiar Supabase de duplicados
                self._limpiar_duplicados_supabase()
                
                # Luego sincronizar datos limpios
                precios_compartidos.sincronizar_catalogo(force=force)
                self.ultima_sincronizacion = datetime.now()
                return True
            except Exception as e:
                print(f"❌ Error en sincronización: {e}")
                # Reintentar una vez más con limpieza local
                try:
                    self._limpiar_y_reintentar()
                    return True
                except Exception as e_retry:
                    print(f"❌ Error en reintento: {e_retry}")
                    return False
    
    def _limpiar_duplicados_supabase(self):
        """Elimina duplicados de Supabase antes de sincronizar."""
        try:
            conn = database.conectar_supabase()
            if not conn:
                return  # Si no hay conexión a Supabase, seguir con local
            
            cursor = conn.cursor()
            
            # Encontrar y eliminar duplicados en productos
            # Mantener el ID más alto (más reciente)
            cursor.execute("""
                DELETE FROM public.productos
                WHERE id NOT IN (
                    SELECT MAX(id) FROM public.productos
                    GROUP BY proveedor_id, codigo_proveedor
                )
                AND (proveedor_id, codigo_proveedor) IN (
                    SELECT proveedor_id, codigo_proveedor
                    FROM public.productos
                    GROUP BY proveedor_id, codigo_proveedor
                    HAVING COUNT(*) > 1
                )
            """)
            
            # Encontrar y eliminar duplicados en proveedores
            cursor.execute("""
                DELETE FROM public.proveedores
                WHERE id NOT IN (
                    SELECT MAX(id) FROM public.proveedores
                    GROUP BY nombre
                )
                AND nombre IN (
                    SELECT nombre FROM public.proveedores
                    GROUP BY nombre
                    HAVING COUNT(*) > 1
                )
            """)
            
            conn.commit()
            if cursor.rowcount > 0:
                print(f"✅ Limpieza en Supabase: {cursor.rowcount} registros removidos")
            conn.close()
        except Exception as e:
            print(f"⚠️  No se pudo limpiar Supabase (continuando): {e}")
    
    def _limpiar_y_reintentar(self):
        """Limpia duplicados locales y reintenta la sincronización."""
        conn = database.conectar()
        if not conn:
            raise RuntimeError("No se pudo conectar a SQLite")
        
        cursor = conn.cursor()
        try:
            # Eliminar duplicados en proveedores (mantener el primero)
            cursor.execute("""
                DELETE FROM proveedores 
                WHERE id NOT IN (
                    SELECT MIN(id) FROM proveedores 
                    GROUP BY nombre
                )
            """)
            
            # Eliminar duplicados en productos (mantener el más reciente)
            cursor.execute("""
                DELETE FROM productos 
                WHERE id NOT IN (
                    SELECT MAX(id) FROM productos 
                    GROUP BY proveedor_id, codigo_proveedor
                )
            """)
            
            conn.commit()
            print("✅ Duplicados limpiados en SQLite local")
            
            # Reintenta sincronización
            precios_compartidos.sincronizar_catalogo(force=True)
            
        except Exception as e:
            conn.rollback()
            raise e
        finally:
            cursor.close()
            conn.close()
    
    def obtener_productos_seguro(self, filtro=""):
        """
        Obtiene productos con sincronización automática y manejo de errores.
        """
        # Sincronizar primero (con reintentos automáticos)
        if not self.sincronizar_catalogo_seguro():
            print("⚠️ Advertencia: La sincronización falló, usando datos locales")
        
        # Consultar de forma segura
        return self._consultar_productos(filtro)
    
    def _consultar_productos(self, filtro=""):
        """Consulta productos sin provocar UNIQUE errors."""
        def normalize_for_search(text):
            text = text.lower().replace(' ', '').replace('-', '').replace('_', '').replace('/', '')
            return text.replace('á', 'a').replace('é', 'e').replace('í', 'i').replace('ó', 'o').replace('ú', 'u').replace('ü', 'u').replace('ñ', 'n')
        
        def normalize_sql_column(column_name):
            n = f"LOWER({column_name})"
            for char in [" ", "-", "_", "/", ".", ",", "(", ")", "[", "]", "*", "+", "|", ":", ";"]:
                n = f"REPLACE({n}, '{char}', '')"
            replacements = [
                ('á','a'),('é','e'),('í','i'),('ó','o'),('ú','u'),('ü','u'),('ñ','n'),
            ]
            for old, new in replacements:
                n = f"REPLACE({n}, '{old}', '{new}')"
            return n
        
        try:
            conexion = database.conectar()
            if not conexion:
                return []
            
            cursor = conexion.cursor()
            tokens = normalize_for_search(filtro).split()
            
            if not tokens:
                return []
            
            norm_cod = normalize_sql_column("codigo_proveedor")
            norm_desc = normalize_sql_column("descripcion")
            
            cond_parts = []
            params = []
            for t in tokens:
                if t:
                    cond_parts.append(f"({norm_cod} LIKE ? OR {norm_desc} LIKE ?)")
                    params.extend([f"%{t}%", f"%{t}%"])
            
            if not cond_parts:
                return []
            
            where_clause = " AND ".join(cond_parts) + " AND estado = 'ACTIVO'"
            query = f"""
                SELECT DISTINCT id, codigo_proveedor, descripcion 
                FROM productos 
                WHERE {where_clause} 
                LIMIT 10
            """
            
            cursor.execute(query, tuple(params))
            resultados = cursor.fetchall()
            conexion.close()
            return resultados
            
        except Exception as e:
            print(f"❌ Error en consulta: {e}")
            return []
    
    def obtener_detalle_producto_seguro(self, codigo_buscado=None, producto_id=None):
        """
        Obtiene detalles de un producto con sincronización y sin UNIQUE errors.
        """
        # Sincronizar primero
        self.sincronizar_catalogo_seguro()
        
        try:
            conexion = database.conectar()
            if not conexion:
                return None
            
            cursor = conexion.cursor()
            
            if producto_id:
                where_clause = "WHERE p.id = ?"
                param = producto_id
            else:
                where_clause = "WHERE p.codigo_proveedor = ?"
                param = codigo_buscado.strip().upper() if codigo_buscado else ""
            
            query = f"""
                SELECT p.descripcion, p.costo_base, p.coeficiente_ganancia, p.iva, 
                       pr.descuento_global, pr.incremento_global, p.codigo_proveedor
                FROM productos p
                JOIN proveedores pr ON p.proveedor_id = pr.id
                {where_clause}
            """
            
            cursor.execute(query, (param,))
            producto = cursor.fetchone()
            conexion.close()
            return producto
            
        except Exception as e:
            print(f"❌ Error obteniendo detalle: {e}")
            return None


# Instancia global compartida
sincronizador = SincronizadorRobusto()
