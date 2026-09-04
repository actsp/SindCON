from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import ACT_rec


PHOTO = "data:image/jpeg;base64,ZmFrZS1pbWFnZQ=="


class ActRecTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "db.json"

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_cadastro_login_portaria_e_reset(self) -> None:
        cadastro = ACT_rec.cadastrar_convidado(
            nome="Maria Silva",
            email="MARIA@example.com",
            cpf="123.456.789-00",
            foto_base64=PHOTO,
            db_path=self.db_path,
        )
        sessao = ACT_rec.login_portaria("admin123")
        portaria = ACT_rec.carregar_portaria(sessao.token, db_path=self.db_path)
        reset = ACT_rec.resetar_todas_bases(sessao.token, db_path=self.db_path)
        portaria_vazia = ACT_rec.carregar_portaria(sessao.token, db_path=self.db_path)

        self.assertTrue(cadastro["created"])
        self.assertTrue(sessao.authenticated)
        self.assertEqual(portaria["guestCount"], 1)
        self.assertTrue(reset["ok"])
        self.assertEqual(portaria_vazia["guestCount"], 0)

    def test_compara_descritores_faciais(self) -> None:
        resultado = ACT_rec.comparar_descritores_faciais(
            descritor_atual=[0.1, 0.2, 0.3],
            descritores_cadastrados=[
                {"guest": {"name": "A"}, "descriptor": [0.9, 0.9, 0.9]},
                {"guest": {"name": "B"}, "descriptor": [0.1, 0.2, 0.31]},
            ],
            threshold=0.48,
        )

        self.assertEqual(resultado["guest"]["name"], "B")


if __name__ == "__main__":
    unittest.main()
