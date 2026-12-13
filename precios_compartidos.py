import json
import math
from datetime import date, datetime
from decimal import Decimal

import psycopg2
from psycopg2.extras import Json, execute_values

import database


PRODUCT_COLUMNS = (
    "id", "proveedor_id", "codigo_proveedor", "descripcion", "costo_base",
    "coeficiente_ganancia", "iva", "estado", "ultima_actualizacion",
    "numero_lista", "fecha_lista",
)
SUPPLIER_COLUMNS = (
    "id", "nombre", "contacto", "descuento_global", "incremento_global",
    "fecha_modif_coeficiente",
)
SETTING_DEFAULTS = {
    "particular_1": 0.15,
    "particular_2": 0.30,
    "recargo_tarjeta": 0.10,
}

_schema_ready = False
_last_synced_version = None


def multiplicador_lista(indice, settings):
    setting_key = {1: "particular_1", 2: "particular_2"}.get(indice)
    if setting_key is None:
        return 1.0
    return 1.0 + float(settings[setting_key])


def _connect():
    connection = database.conectar_supabase()
    if connection is None:
        raise RuntimeError("No se pudo conectar a Supabase; no se aplicaron cambios.")
    return connection


def _ensure_schema():
    global _schema_ready
    if _schema_ready:
        return

    connection = _connect()
    try:
        with connection.cursor() as cursor:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS public.price_sync_state (
                    id SMALLINT PRIMARY KEY CHECK (id = 1),
                    version BIGINT NOT NULL DEFAULT 1
                )
            """)
            cursor.execute("""
                INSERT INTO public.price_sync_state (id, version)
                VALUES (1, 1)
                ON CONFLICT (id) DO NOTHING
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS public.price_settings (
                    setting_key TEXT PRIMARY KEY,
                    percent DOUBLE PRECISION NOT NULL,
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS public.price_change_history (
                    id BIGSERIAL PRIMARY KEY,
                    changed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    change_type TEXT NOT NULL,
                    entity_id TEXT NOT NULL,
                    description TEXT NOT NULL,
                    before_state JSONB,
                    after_state JSONB,
                    undone_at TIMESTAMPTZ,
                    undo_movement_id BIGINT REFERENCES public.price_change_history(id)
                )
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS price_change_history_changed_at_idx
                ON public.price_change_history (changed_at DESC, id DESC)
            """)
            cursor.executemany("""
                INSERT INTO public.price_settings (setting_key, percent)
                VALUES (%s, %s)
                ON CONFLICT (setting_key) DO NOTHING
            """, list(SETTING_DEFAULTS.items()))
            cursor.execute("""
                CREATE OR REPLACE FUNCTION public.bump_price_sync_version()
                RETURNS trigger AS $$
                BEGIN
                    UPDATE public.price_sync_state
                    SET version = version + 1
                    WHERE id = 1;
                    RETURN NULL;
                END;
                $$ LANGUAGE plpgsql
            """)
            for table, trigger_name in (
                ("productos", "productos_price_sync_version"),
                ("proveedores", "proveedores_price_sync_version"),
            ):
                cursor.execute("""
                    DO $$
                    BEGIN
                        IF NOT EXISTS (
                            SELECT 1 FROM pg_trigger WHERE tgname = %s
                        ) THEN
                            EXECUTE 'CREATE TRIGGER %s
                                AFTER INSERT OR UPDATE OR DELETE ON public.%s
                                FOR EACH STATEMENT
                                EXECUTE FUNCTION public.bump_price_sync_version()';
                        END IF;
                    END;
                    $$
                """ % (psycopg2.extensions.adapt(trigger_name).getquoted().decode(),
                       trigger_name, table))
            cursor.execute(
                "DROP TRIGGER IF EXISTS settings_price_sync_version ON public.price_settings"
            )
        connection.commit()
        _schema_ready = True
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def _json_safe(value):
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    return value


def _fetch_dict(cursor, row):
    if row is None:
        return None
    return dict(zip((column[0] for column in cursor.description), row))


def _get_product(cursor, product_id):
    cursor.execute(
        "SELECT * FROM public.productos WHERE id = %s FOR UPDATE",
        (product_id,),
    )
    return _fetch_dict(cursor, cursor.fetchone())


def _get_supplier_snapshot(cursor, supplier_id):
    cursor.execute(
        "SELECT * FROM public.proveedores WHERE id = %s FOR UPDATE",
        (supplier_id,),
    )
    supplier = _fetch_dict(cursor, cursor.fetchone())
    cursor.execute(
        "SELECT * FROM public.productos WHERE proveedor_id = %s ORDER BY id FOR UPDATE",
        (supplier_id,),
    )
    columns = [column[0] for column in cursor.description]
    products = [dict(zip(columns, row)) for row in cursor.fetchall()]
    return {"proveedor": supplier, "productos": products}


def _get_supplier(cursor, supplier_id):
    cursor.execute(
        "SELECT * FROM public.proveedores WHERE id = %s FOR UPDATE",
        (supplier_id,),
    )
    return _fetch_dict(cursor, cursor.fetchone())


def _get_settings(cursor, for_update=False):
    lock_clause = " FOR UPDATE" if for_update else ""
    cursor.execute(
        "SELECT setting_key, percent FROM public.price_settings "
        "ORDER BY setting_key" + lock_clause
    )
    return {key: float(value) for key, value in cursor.fetchall()}


def _write_history(cursor, change_type, entity_id, description, before, after):
    cursor.execute("""
        INSERT INTO public.price_change_history
            (change_type, entity_id, description, before_state, after_state)
        VALUES (%s, %s, %s, %s, %s)
        RETURNING id
    """, (
        change_type,
        str(entity_id),
        description,
        Json(_json_safe(before)),
        Json(_json_safe(after)),
    ))
    return cursor.fetchone()[0]


def _upsert_product(cursor, product):
    columns = list(PRODUCT_COLUMNS)
    values = [product.get(column) for column in columns]
    updates = ", ".join(
        f"{column} = EXCLUDED.{column}" for column in columns if column != "id"
    )
    cursor.execute(
        f"INSERT INTO public.productos ({', '.join(columns)}) "
        f"VALUES ({', '.join(['%s'] * len(columns))}) "
        f"ON CONFLICT (id) DO UPDATE SET {updates}",
        values,
    )


def _upsert_supplier(cursor, supplier):
    cursor.execute(
        "SELECT id FROM public.proveedores WHERE nombre = %s AND id <> %s LIMIT 1",
        (supplier["nombre"], supplier["id"]),
    )
    if cursor.fetchone():
        raise ValueError(
            f"No se puede restaurar el proveedor '{supplier['nombre']}' "
            "porque ese nombre ya está en uso."
        )
    columns = list(SUPPLIER_COLUMNS)
    values = [supplier.get(column) for column in columns]
    updates = ", ".join(
        f"{column} = EXCLUDED.{column}" for column in columns if column != "id"
    )
    cursor.execute(
        f"INSERT INTO public.proveedores ({', '.join(columns)}) "
        f"VALUES ({', '.join(['%s'] * len(columns))}) "
        f"ON CONFLICT (id) DO UPDATE SET {updates}",
        values,
    )


def _restore_snapshot(cursor, change_type, entity_id, state):
    if change_type in ("product", "undo_product"):
        product = state.get("producto") if state else None
        if product is None:
            cursor.execute(
                "UPDATE public.productos SET estado = 'INACTIVO' WHERE id = %s",
                (int(entity_id),),
            )
        else:
            _upsert_product(cursor, product)
        return

    if change_type in ("supplier", "supplier_coefficients", "undo_supplier"):
        snapshot = state or {"proveedor": None, "productos": []}
        supplier = snapshot.get("proveedor")
        if supplier is None:
            cursor.execute(
                "UPDATE public.productos SET proveedor_id = NULL "
                "WHERE proveedor_id = %s",
                (int(entity_id),),
            )
            cursor.execute("DELETE FROM public.proveedores WHERE id = %s", (int(entity_id),))
            return

        _upsert_supplier(cursor, supplier)
        products = snapshot.get("productos", [])
        product_ids = [product["id"] for product in products]
        if product_ids:
            cursor.execute(
                "UPDATE public.productos SET estado = 'INACTIVO' "
                "WHERE proveedor_id = %s AND NOT (id = ANY(%s))",
                (int(entity_id), product_ids),
            )
        else:
            cursor.execute(
                "UPDATE public.productos SET estado = 'INACTIVO' "
                "WHERE proveedor_id = %s",
                (int(entity_id),),
            )
        for product in products:
            _upsert_product(cursor, product)
        return

    if change_type in ("supplier_percentages", "undo_supplier_percentages"):
        supplier = (state or {}).get("proveedor")
        if supplier is not None:
            _upsert_supplier(cursor, supplier)
        return

    if change_type in ("settings", "undo_settings"):
        settings = state or {}
        for key, percent in settings.items():
            cursor.execute("""
                INSERT INTO public.price_settings (setting_key, percent, updated_at)
                VALUES (%s, %s, CURRENT_TIMESTAMP)
                ON CONFLICT (setting_key)
                DO UPDATE SET percent = EXCLUDED.percent, updated_at = EXCLUDED.updated_at
            """, (key, percent))
        return

    raise ValueError(f"No se puede deshacer el tipo de cambio '{change_type}'.")


def sincronizar_catalogo(force=False):
    """Actualiza el caché SQLite si la versión central del catálogo cambió."""
    global _last_synced_version
    _ensure_schema()

    cloud = _connect()
    try:
        with cloud.cursor() as cursor:
            cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            cursor.execute("SELECT version FROM public.price_sync_state WHERE id = 1")
            version = cursor.fetchone()[0]
            if not force and version == _last_synced_version:
                cloud.commit()
                return False

            cursor.execute(
                "SELECT " + ", ".join(SUPPLIER_COLUMNS) +
                " FROM public.proveedores ORDER BY id"
            )
            suppliers = cursor.fetchall()
            cursor.execute(
                "SELECT " + ", ".join(PRODUCT_COLUMNS) +
                " FROM public.productos ORDER BY id"
            )
            products = cursor.fetchall()

        local = database.conectar()
        if local is None:
            raise RuntimeError("No se pudo abrir la caché local de precios.")
        try:
            local_cursor = local.cursor()
            local_cursor.execute("UPDATE productos SET estado = 'INACTIVO'")
            local_cursor.execute("""
                CREATE TEMP TABLE IF NOT EXISTS cloud_supplier_ids (
                    id INTEGER PRIMARY KEY
                )
            """)
            local_cursor.execute("DELETE FROM cloud_supplier_ids")
            local_cursor.executemany(
                "INSERT INTO cloud_supplier_ids (id) VALUES (?)",
                [(supplier[0],) for supplier in suppliers],
            )
            local_cursor.execute("""
                DELETE FROM proveedores
                WHERE id NOT IN (SELECT id FROM cloud_supplier_ids)
            """)

            supplier_placeholders = ", ".join(["?"] * len(SUPPLIER_COLUMNS))
            supplier_updates = ", ".join(
                f"{column}=excluded.{column}"
                for column in SUPPLIER_COLUMNS if column != "id"
            )
            local_cursor.executemany(
                f"INSERT INTO proveedores ({', '.join(SUPPLIER_COLUMNS)}) "
                f"VALUES ({supplier_placeholders}) "
                f"ON CONFLICT(id) DO UPDATE SET {supplier_updates}",
                suppliers,
            )

            product_placeholders = ", ".join(["?"] * len(PRODUCT_COLUMNS))
            product_updates = ", ".join(
                f"{column}=excluded.{column}"
                for column in PRODUCT_COLUMNS if column != "id"
            )
            # Usar ON CONFLICT con la clave unica que es (proveedor_id, codigo_proveedor)
            # para evitar duplicate key errors
            local_cursor.executemany(
                f"INSERT INTO productos ({', '.join(PRODUCT_COLUMNS)}) "
                f"VALUES ({product_placeholders}) "
                f"ON CONFLICT(proveedor_id, codigo_proveedor) DO UPDATE SET {product_updates}",
                products,
            )
            local.commit()
        except Exception:
            local.rollback()
            raise
        finally:
            local.close()

        cloud.commit()
        _last_synced_version = version
        return True
    except Exception:
        cloud.rollback()
        raise
    finally:
        cloud.close()


def inicializar():
    """Prepara el historial/porcentajes compartidos y carga el catálogo central."""
    _ensure_schema()
    sincronizar_catalogo(force=True)


def _sincronizar_despues_de_guardar():
    try:
        sincronizar_catalogo(force=True)
    except Exception as error:
        raise RuntimeError(
            "El cambio ya quedó guardado en Supabase, pero esta PC no pudo "
            "refrescar su caché. Actualizá la pantalla; no vuelvas a cargar "
            "el cambio antes de verificar el historial."
        ) from error


def obtener_configuracion():
    _ensure_schema()
    connection = _connect()
    try:
        with connection.cursor() as cursor:
            settings = _get_settings(cursor)
        connection.commit()
        return {**SETTING_DEFAULTS, **settings}
    finally:
        connection.close()


def actualizar_configuracion(particular_1, particular_2, recargo_tarjeta):
    values = {
        "particular_1": float(particular_1),
        "particular_2": float(particular_2),
        "recargo_tarjeta": float(recargo_tarjeta),
    }
    if any(not math.isfinite(value) or value < 0 for value in values.values()):
        raise ValueError("Los porcentajes deben ser números finitos no negativos.")

    _ensure_schema()
    connection = _connect()
    try:
        with connection.cursor() as cursor:
            before = _get_settings(cursor, for_update=True)
            for key, percent in values.items():
                cursor.execute("""
                    INSERT INTO public.price_settings (setting_key, percent, updated_at)
                    VALUES (%s, %s, CURRENT_TIMESTAMP)
                    ON CONFLICT (setting_key)
                    DO UPDATE SET percent = EXCLUDED.percent, updated_at = EXCLUDED.updated_at
                """, (key, percent))
            after = _get_settings(cursor)
            _write_history(
                cursor, "settings", "global",
                "Actualización de porcentajes globales de precios", before, after,
            )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def actualizar_producto(product_id, descripcion, costo_base):
    _ensure_schema()
    connection = _connect()
    try:
        with connection.cursor() as cursor:
            before = _get_product(cursor, product_id)
            if before is None:
                raise ValueError("El producto ya no existe en el catálogo compartido.")
            cursor.execute("""
                UPDATE public.productos
                SET descripcion = %s, costo_base = %s, ultima_actualizacion = CURRENT_DATE
                WHERE id = %s
            """, (descripcion, float(costo_base), product_id))
            after = _get_product(cursor, product_id)
            _write_history(
                cursor, "product", product_id,
                f"Edición de costo/descripción del producto {before['codigo_proveedor']}",
                {"producto": before}, {"producto": after},
            )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    _sincronizar_despues_de_guardar()


def crear_proveedor(nombre, contacto):
    _ensure_schema()
    connection = _connect()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT pg_advisory_xact_lock(hashtext(lower(%s)))",
                (nombre,),
            )
            cursor.execute(
                "SELECT 1 FROM public.proveedores WHERE nombre = %s LIMIT 1",
                (nombre,),
            )
            if cursor.fetchone():
                raise ValueError(f"Ya existe un proveedor llamado '{nombre}'.")
            cursor.execute("""
                INSERT INTO public.proveedores (nombre, contacto)
                VALUES (%s, %s)
                RETURNING id
            """, (nombre, contacto))
            supplier_id = cursor.fetchone()[0]
            after = _get_supplier_snapshot(cursor, supplier_id)
            _write_history(
                cursor, "supplier", supplier_id,
                f"Creación del proveedor {nombre}",
                {"proveedor": None, "productos": []}, after,
            )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    _sincronizar_despues_de_guardar()
    return supplier_id


def actualizar_proveedor(supplier_id, nombre, contacto):
    _ensure_schema()
    connection = _connect()
    try:
        with connection.cursor() as cursor:
            before = _get_supplier_snapshot(cursor, supplier_id)
            if before["proveedor"] is None:
                raise ValueError("El proveedor ya no existe en Supabase.")
            cursor.execute(
                "SELECT pg_advisory_xact_lock(hashtext(lower(%s)))",
                (nombre,),
            )
            cursor.execute(
                "SELECT 1 FROM public.proveedores WHERE nombre = %s AND id <> %s LIMIT 1",
                (nombre, supplier_id),
            )
            if cursor.fetchone():
                raise ValueError(f"Ya existe un proveedor llamado '{nombre}'.")
            cursor.execute("""
                UPDATE public.proveedores SET nombre = %s, contacto = %s
                WHERE id = %s
            """, (nombre, contacto, supplier_id))
            after = _get_supplier_snapshot(cursor, supplier_id)
            _write_history(
                cursor, "supplier", supplier_id,
                f"Edición del proveedor {nombre}", before, after,
            )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    _sincronizar_despues_de_guardar()


def eliminar_proveedor(supplier_id):
    _ensure_schema()
    connection = _connect()
    try:
        with connection.cursor() as cursor:
            before = _get_supplier_snapshot(cursor, supplier_id)
            supplier = before["proveedor"]
            if supplier is None:
                raise ValueError("El proveedor ya no existe en Supabase.")
            cursor.execute(
                "UPDATE public.productos SET proveedor_id = NULL WHERE proveedor_id = %s",
                (supplier_id,),
            )
            cursor.execute("DELETE FROM public.proveedores WHERE id = %s", (supplier_id,))
            after = _get_supplier_snapshot(cursor, supplier_id)
            _write_history(
                cursor, "supplier", supplier_id,
                f"Eliminación del proveedor {supplier['nombre']}", before, after,
            )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    _sincronizar_despues_de_guardar()


def reiniciar_porcentajes_proveedores():
    _ensure_schema()
    connection = _connect()
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT id FROM public.proveedores ORDER BY id")
            supplier_ids = [row[0] for row in cursor.fetchall()]
            changed = 0
            for supplier_id in supplier_ids:
                before_supplier = _get_supplier(cursor, supplier_id)
                if not (
                    before_supplier.get("descuento_global")
                    or before_supplier.get("incremento_global")
                ):
                    continue
                cursor.execute("""
                    UPDATE public.proveedores
                    SET descuento_global = 0, incremento_global = 0
                    WHERE id = %s
                """, (supplier_id,))
                after_supplier = _get_supplier(cursor, supplier_id)
                _write_history(
                    cursor, "supplier_percentages", supplier_id,
                    f"Reinicio de descuentos e incrementos para "
                    f"{before_supplier['nombre']}",
                    {"proveedor": before_supplier},
                    {"proveedor": after_supplier},
                )
                changed += 1
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    _sincronizar_despues_de_guardar()
    return changed


def actualizar_coeficientes_proveedor(supplier_id, coefficient):
    _ensure_schema()
    connection = _connect()
    try:
        with connection.cursor() as cursor:
            before = _get_supplier_snapshot(cursor, supplier_id)
            if before["proveedor"] is None:
                raise ValueError("El proveedor ya no existe en el catálogo compartido.")
            actualizados = len(before["productos"])
            cursor.execute("""
                UPDATE public.productos SET coeficiente_ganancia = %s
                WHERE proveedor_id = %s
            """, (float(coefficient), supplier_id))
            cursor.execute("""
                UPDATE public.proveedores
                SET fecha_modif_coeficiente = CURRENT_DATE WHERE id = %s
            """, (supplier_id,))
            after = _get_supplier_snapshot(cursor, supplier_id)
            _write_history(
                cursor, "supplier_coefficients", supplier_id,
                f"Cambio de coeficiente de todos los productos del proveedor "
                f"{before['proveedor']['nombre']}",
                before, after,
            )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    _sincronizar_despues_de_guardar()
    return actualizados


def actualizar_parametros_proveedor(supplier_id, descuento, incremento, coefficient):
    descuento = float(descuento)
    incremento = float(incremento)
    if not math.isfinite(descuento) or not 0 <= descuento <= 1:
        raise ValueError("El descuento adicional debe estar entre 0 y 100%.")
    if not math.isfinite(incremento) or incremento < 0:
        raise ValueError("El incremento adicional debe ser un número finito no negativo.")

    _ensure_schema()
    connection = _connect()
    try:
        with connection.cursor() as cursor:
            before = _get_supplier_snapshot(cursor, supplier_id)
            if before["proveedor"] is None:
                raise ValueError("El proveedor ya no existe en el catálogo compartido.")
            proveedor = before["proveedor"]
            descuento_actual = float(proveedor.get("descuento_global") or 0)
            incremento_actual = float(proveedor.get("incremento_global") or 0)
            if (not math.isfinite(descuento_actual) or not 0 <= descuento_actual <= 1
                    or not math.isfinite(incremento_actual) or incremento_actual < 0):
                raise ValueError("Los porcentajes guardados del proveedor no son válidos.")
            descuento_total = descuento_actual
            incremento_total = incremento_actual
            if descuento:
                descuento_total = 1 - (1 - descuento_actual) * (1 - descuento)
            if incremento:
                incremento_total = (1 + incremento_actual) * (1 + incremento) - 1
            if not math.isfinite(incremento_total):
                raise ValueError("El incremento acumulado es demasiado grande.")
            actualizados = sum(
                1 for product in before["productos"]
                if product.get("estado") == "ACTIVO"
            )
            cursor.execute("""
                UPDATE public.proveedores
                SET descuento_global = %s, incremento_global = %s,
                    fecha_modif_coeficiente = CURRENT_DATE
                WHERE id = %s
            """, (descuento_total, incremento_total, supplier_id))
            cursor.execute("""
                UPDATE public.productos SET coeficiente_ganancia = %s
                WHERE proveedor_id = %s AND estado = 'ACTIVO'
            """, (float(coefficient), supplier_id))
            after = _get_supplier_snapshot(cursor, supplier_id)
            _write_history(
                cursor, "supplier_coefficients", supplier_id,
                f"Cambio de porcentajes y coeficientes del proveedor "
                f"{before['proveedor']['nombre']}",
                before, after,
            )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    _sincronizar_despues_de_guardar()
    return actualizados


def importar_lista_proveedor(
    supplier_id, products, numero_lista, fecha_lista,
    descuento, incremento, coefficient,
):
    _ensure_schema()
    connection = _connect()
    try:
        with connection.cursor() as cursor:
            before = _get_supplier_snapshot(cursor, supplier_id)
            if before["proveedor"] is None:
                raise ValueError("El proveedor ya no existe en el catálogo compartido.")

            cursor.execute("""
                UPDATE public.proveedores
                SET descuento_global = %s, incremento_global = %s,
                    fecha_modif_coeficiente = CURRENT_DATE
                WHERE id = %s
            """, (descuento, incremento, supplier_id))
            cursor.execute(
                "UPDATE public.productos SET estado = 'INACTIVO' WHERE proveedor_id = %s",
                (supplier_id,),
            )

            products_by_code = {}
            for product in products:
                products_by_code[product["codigo_proveedor"]] = (
                    supplier_id,
                    product["codigo_proveedor"],
                    product["descripcion"],
                    product["costo_base"],
                    coefficient,
                    0.21,
                    "ACTIVO",
                    product["ultima_actualizacion"],
                    numero_lista,
                    fecha_lista,
                )
            values = list(products_by_code.values())
            if values:
                execute_values(cursor, """
                    INSERT INTO public.productos (
                        proveedor_id, codigo_proveedor, descripcion, costo_base,
                        coeficiente_ganancia, iva, estado, ultima_actualizacion,
                        numero_lista, fecha_lista
                    ) VALUES %s
                    ON CONFLICT (proveedor_id, codigo_proveedor)
                    DO UPDATE SET
                        descripcion = EXCLUDED.descripcion,
                        costo_base = EXCLUDED.costo_base,
                        coeficiente_ganancia = EXCLUDED.coeficiente_ganancia,
                        estado = EXCLUDED.estado,
                        ultima_actualizacion = EXCLUDED.ultima_actualizacion,
                        numero_lista = EXCLUDED.numero_lista,
                        fecha_lista = EXCLUDED.fecha_lista
                """, values)

            after = _get_supplier_snapshot(cursor, supplier_id)
            _write_history(
                cursor, "supplier", supplier_id,
                f"Importación de lista para {before['proveedor']['nombre']}",
                before, after,
            )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    _sincronizar_despues_de_guardar()
    return len(products)


def eliminar_producto(product_id):
    _ensure_schema()
    connection = _connect()
    try:
        with connection.cursor() as cursor:
            before = _get_product(cursor, product_id)
            if before is None:
                raise ValueError("El producto ya no existe en el catálogo compartido.")
            cursor.execute(
                "UPDATE public.productos SET estado = 'INACTIVO' WHERE id = %s",
                (product_id,),
            )
            after = _get_product(cursor, product_id)
            _write_history(
                cursor, "product", product_id,
                f"Desactivación del producto {before['codigo_proveedor']}",
                {"producto": before}, {"producto": after},
            )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    _sincronizar_despues_de_guardar()


def eliminar_productos_proveedor(supplier_id):
    _ensure_schema()
    connection = _connect()
    try:
        with connection.cursor() as cursor:
            before = _get_supplier_snapshot(cursor, supplier_id)
            if before["proveedor"] is None:
                raise ValueError("El proveedor ya no existe en el catálogo compartido.")
            cursor.execute(
                "UPDATE public.productos SET estado = 'INACTIVO' WHERE proveedor_id = %s",
                (supplier_id,),
            )
            after = _get_supplier_snapshot(cursor, supplier_id)
            _write_history(
                cursor, "supplier", supplier_id,
                f"Desactivación de productos del proveedor {before['proveedor']['nombre']}",
                before, after,
            )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    _sincronizar_despues_de_guardar()


def obtener_historial():
    _ensure_schema()
    connection = _connect()
    try:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT id, changed_at, change_type, entity_id, description, undone_at
                FROM public.price_change_history
                ORDER BY changed_at DESC, id DESC
            """)
            result = cursor.fetchall()
        connection.commit()
        return result
    finally:
        connection.close()


def obtener_detalle_historial(movement_id):
    _ensure_schema()
    connection = _connect()
    try:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT before_state, after_state
                FROM public.price_change_history
                WHERE id = %s
            """, (movement_id,))
            result = cursor.fetchone()
            if result is None:
                raise ValueError("El movimiento ya no existe.")
        connection.commit()
        return result
    finally:
        connection.close()


def resumir_estado(state):
    if not state:
        return "Sin datos"
    if "particular_1" in state or "recargo_tarjeta" in state:
        return (
            f"Particular 1: {state.get('particular_1', 0) * 100:g}%\n"
            f"Particular 2: {state.get('particular_2', 0) * 100:g}%\n"
            f"Tarjeta: {state.get('recargo_tarjeta', 0) * 100:g}%"
        )
    product = state.get("producto")
    if "producto" in state:
        if product is None:
            return "Producto inexistente"
        return (
            f"Código: {product.get('codigo_proveedor', '')}\n"
            f"Descripción: {product.get('descripcion', '')}\n"
            f"Costo base: {product.get('costo_base', '')}\n"
            f"Coeficiente: {product.get('coeficiente_ganancia', '')}\n"
            f"Estado: {product.get('estado', '')}"
        )
    supplier = state.get("proveedor")
    if "proveedor" in state:
        if supplier is None:
            return "Proveedor inexistente"
        products = state.get("productos", [])
        active = sum(product.get("estado") == "ACTIVO" for product in products)
        summary = (
            f"Proveedor: {supplier.get('nombre', '')}\n"
            f"Descuento: {(supplier.get('descuento_global') or 0) * 100:g}%\n"
            f"Incremento: {(supplier.get('incremento_global') or 0) * 100:g}%\n"
        )
        if "productos" in state:
            summary += f"Productos activos: {active} de {len(products)}"
            sample = products[:10]
            if sample:
                summary += "\n\nMuestra (código | costo | coef. | estado):\n"
                summary += "\n".join(
                    f"{product.get('codigo_proveedor', '')} | "
                    f"{product.get('costo_base', '')} | "
                    f"{product.get('coeficiente_ganancia', '')} | "
                    f"{product.get('estado', '')}"
                    for product in sample
                )
        return summary
    return json.dumps(_json_safe(state), ensure_ascii=False, indent=2)


def deshacer_movimiento(movement_id):
    _ensure_schema()
    connection = _connect()
    try:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT change_type, entity_id, description, before_state
                FROM public.price_change_history
                WHERE id = %s AND undone_at IS NULL
                FOR UPDATE
            """, (movement_id,))
            movement = cursor.fetchone()
            if movement is None:
                raise ValueError("El movimiento ya no existe.")
            change_type, entity_id, description, before_state = movement
            current_state = None
            if change_type in ("product", "undo_product"):
                current_state = {"producto": _get_product(cursor, int(entity_id))}
                restore_type = "product"
                undo_type = "undo_product"
            elif change_type in ("supplier", "supplier_coefficients", "undo_supplier"):
                current_state = _get_supplier_snapshot(cursor, int(entity_id))
                restore_type = "supplier"
                undo_type = "undo_supplier"
            elif change_type in ("supplier_percentages", "undo_supplier_percentages"):
                current_supplier = _get_supplier(cursor, int(entity_id))
                if current_supplier is None:
                    raise ValueError(
                        "El proveedor fue eliminado. Deshacé primero su eliminación "
                        "antes de revertir porcentajes anteriores."
                    )
                current_state = {"proveedor": current_supplier}
                restore_type = "supplier_percentages"
                undo_type = "undo_supplier_percentages"
            elif change_type in ("settings", "undo_settings"):
                current_state = _get_settings(cursor)
                restore_type = "settings"
                undo_type = "undo_settings"
            else:
                raise ValueError(f"Tipo de movimiento no reversible: {change_type}.")

            _restore_snapshot(cursor, restore_type, entity_id, before_state)

            if restore_type == "product":
                after_state = {"producto": _get_product(cursor, int(entity_id))}
            elif restore_type == "supplier":
                after_state = _get_supplier_snapshot(cursor, int(entity_id))
            elif restore_type == "supplier_percentages":
                after_state = {"proveedor": _get_supplier(cursor, int(entity_id))}
            else:
                after_state = _get_settings(cursor)

            undo_id = _write_history(
                cursor, undo_type, entity_id,
                f"Reversión del movimiento #{movement_id}: {description}",
                current_state, after_state,
            )
            cursor.execute("""
                UPDATE public.price_change_history
                SET undone_at = CURRENT_TIMESTAMP, undo_movement_id = %s
                WHERE id = %s
            """, (undo_id, movement_id))
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    _sincronizar_despues_de_guardar()
