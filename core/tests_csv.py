"""Proteção contra injeção de fórmula nas células de texto do CSV."""
from django.test import SimpleTestCase

from core.seguranca import texto_csv


class TextoCsvTests(SimpleTestCase):
    def test_prefixa_todo_inicio_de_formula(self):
        for inicio in ("=", "+", "-", "@", "\t", "\r", "\n"):
            with self.subTest(inicio=repr(inicio)):
                self.assertEqual(texto_csv(inicio + "SOMA(A1)"), "'" + inicio + "SOMA(A1)")

    def test_hyperlink(self):
        self.assertEqual(texto_csv('=HYPERLINK("http://x";"y")'), '\'=HYPERLINK("http://x";"y")')

    def test_texto_comum_nao_muda(self):
        for texto in ("Ana Souza", "Rua das Flores, 10", "Conta = energia", "", "Cabo 2mm - conector"):
            with self.subTest(texto=texto):
                self.assertEqual(texto_csv(texto), texto)

    def test_none_vira_vazio(self):
        self.assertEqual(texto_csv(None), "")
