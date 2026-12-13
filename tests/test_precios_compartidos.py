import unittest
from datetime import date, datetime
from decimal import Decimal
from unittest.mock import MagicMock, patch

import precios_compartidos


class TestPreciosCompartidos(unittest.TestCase):
    def test_multiplicador_usa_porcentajes_compartidos(self):
        settings = {
            "particular_1": 0.175,
            "particular_2": 0.32,
        }

        self.assertEqual(precios_compartidos.multiplicador_lista(0, settings), 1.0)
        self.assertAlmostEqual(
            precios_compartidos.multiplicador_lista(1, settings), 1.175
        )
        self.assertAlmostEqual(
            precios_compartidos.multiplicador_lista(2, settings), 1.32
        )

    def test_serializa_valores_de_postgres_para_historial(self):
        value = {
            "fecha": date(2026, 12, 9),
            "momento": datetime(2026, 12, 9, 12, 30),
            "costo": Decimal("12.50"),
        }

        self.assertEqual(
            precios_compartidos._json_safe(value),
            {
                "fecha": "2026-12-09",
                "momento": "2026-12-09T12:30:00",
                "costo": 12.5,
            },
        )

    def test_rechaza_porcentajes_no_finitos_o_negativos(self):
        for invalid_value in (-0.01, float("nan"), float("inf")):
            with self.subTest(value=invalid_value):
                with self.assertRaises(ValueError):
                    precios_compartidos.actualizar_configuracion(
                        invalid_value, 0.30, 0.10
                    )

    def test_actualizacion_acumula_porcentajes_del_proveedor(self):
        snapshot = {
            "proveedor": {
                "nombre": "Proveedor",
                "descuento_global": 0.10,
                "incremento_global": 0.20,
            },
            "productos": [{"estado": "ACTIVO"}],
        }
        connection = MagicMock()
        cursor = connection.cursor.return_value.__enter__.return_value
        with patch.object(precios_compartidos, "_ensure_schema"), \
             patch.object(precios_compartidos, "_connect", return_value=connection), \
             patch.object(precios_compartidos, "_get_supplier_snapshot", return_value=snapshot), \
             patch.object(precios_compartidos, "_write_history"), \
             patch.object(precios_compartidos, "_sincronizar_despues_de_guardar"):
            cantidad = precios_compartidos.actualizar_parametros_proveedor(
                7, 0.10, 0.10, 1.6
            )

        descuento, incremento, supplier_id = cursor.execute.call_args_list[0].args[1]
        self.assertAlmostEqual(descuento, 0.19)
        self.assertAlmostEqual(incremento, 0.32)
        precio_anterior = 100 * (1 - 0.10) * (1 + 0.20)
        precio_nuevo = 100 * (1 - descuento) * (1 + incremento)
        self.assertAlmostEqual(precio_nuevo, precio_anterior * 0.9 * 1.1)
        self.assertEqual(supplier_id, 7)
        self.assertEqual(cantidad, 1)

    def test_rechaza_variaciones_invalidas_sin_conectar(self):
        for descuento, incremento in (
            (-0.01, 0), (1.01, 0), (float("nan"), 0),
            (0, -0.01), (0, float("inf")),
        ):
            with self.subTest(descuento=descuento, incremento=incremento), \
                 patch.object(precios_compartidos, "_ensure_schema") as ensure_schema, \
                 patch.object(precios_compartidos, "_connect"):
                with self.assertRaises(ValueError):
                    precios_compartidos.actualizar_parametros_proveedor(
                        7, descuento, incremento, 1.6
                    )
                ensure_schema.assert_not_called()

    def test_sin_variaciones_conserva_porcentajes_guardados(self):
        snapshot = {
            "proveedor": {
                "nombre": "Proveedor",
                "descuento_global": 0.1,
                "incremento_global": 0.2,
            },
            "productos": [],
        }
        connection = MagicMock()
        cursor = connection.cursor.return_value.__enter__.return_value
        with patch.object(precios_compartidos, "_ensure_schema"), \
             patch.object(precios_compartidos, "_connect", return_value=connection), \
             patch.object(precios_compartidos, "_get_supplier_snapshot", return_value=snapshot), \
             patch.object(precios_compartidos, "_write_history"), \
             patch.object(precios_compartidos, "_sincronizar_despues_de_guardar"):
            precios_compartidos.actualizar_parametros_proveedor(7, 0, 0, 1.6)

        self.assertEqual(cursor.execute.call_args_list[0].args[1], (0.1, 0.2, 7))

    def test_dos_incrementos_sucesivos_del_diez_por_ciento(self):
        snapshot = {
            "proveedor": {
                "nombre": "Proveedor",
                "descuento_global": 0.0,
                "incremento_global": 0.0,
            },
            "productos": [],
        }
        connection = MagicMock()
        cursor = connection.cursor.return_value.__enter__.return_value

        def guardar(query, params):
            if "UPDATE public.proveedores" in query:
                snapshot["proveedor"]["descuento_global"] = params[0]
                snapshot["proveedor"]["incremento_global"] = params[1]

        cursor.execute.side_effect = guardar
        with patch.object(precios_compartidos, "_ensure_schema"), \
             patch.object(precios_compartidos, "_connect", return_value=connection), \
             patch.object(precios_compartidos, "_get_supplier_snapshot", return_value=snapshot), \
             patch.object(precios_compartidos, "_write_history"), \
             patch.object(precios_compartidos, "_sincronizar_despues_de_guardar"):
            precios_compartidos.actualizar_parametros_proveedor(7, 0, 0.1, 1.6)
            precios_compartidos.actualizar_parametros_proveedor(7, 0, 0.1, 1.6)

        self.assertAlmostEqual(snapshot["proveedor"]["incremento_global"], 0.21)


if __name__ == "__main__":
    unittest.main()
