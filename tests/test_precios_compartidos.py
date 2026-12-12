import unittest
from datetime import date, datetime
from decimal import Decimal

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


if __name__ == "__main__":
    unittest.main()
