import unittest
from unittest.mock import patch

import pandas as pd

import importar_excel


class TestImportarExcel(unittest.TestCase):
    def test_importacion_conserva_porcentajes_indicados(self):
        dataframe = pd.DataFrame([
            {"codigo": "A1", "descripcion": "Producto", "costo": 100}
        ])
        with patch.object(importar_excel.os.path, "exists", return_value=True), \
             patch.object(importar_excel.pd, "read_excel", return_value=dataframe), \
             patch.object(importar_excel.precios_compartidos, "importar_lista_proveedor",
                          return_value=1) as importar:
            resultado = importar_excel._ejecutar_importacion(
                7, "lista.xlsx", "1", "2026-12-12", 0.1, 0.2, 1.6
            )

        args = importar.call_args.args
        self.assertEqual(args[0], 7)
        self.assertEqual(args[1][0]["costo_base"], 100)
        self.assertEqual(args[4:], (0.1, 0.2, 1.6))
        self.assertIn("1 productos", resultado)


if __name__ == "__main__":
    unittest.main()
