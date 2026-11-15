"""Testes da fase de entrega: comandos administrativos e proteção por login."""
import csv
import io
import shutil
import tempfile
from datetime import date
from decimal import Decimal
from pathlib import Path

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from cobrancas.models import Cobranca
from core import fabrica

RAIZ = Path(__file__).resolve().parent.parent


class ComandosTests(TestCase):
    def setUp(self):
        self.pasta = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.pasta, ignore_errors=True)

    def test_exportar_dados(self):
        ana = fabrica.associado("Ana")
        Cobranca.objects.create(associado=ana, tipo="MENSALIDADE", competencia=date(2026, 6, 1), valor=Decimal("40"))
        call_command("exportar_dados", "--destino", str(self.pasta), stdout=io.StringIO())
        nomes = sorted(p.name for p in self.pasta.iterdir())
        self.assertEqual(nomes, ["associados.csv", "cobrancas.csv", "despesas.csv", "fechamentos.csv", "leituras.csv", "pagamentos.csv"])
        with (self.pasta / "cobrancas.csv").open(encoding="utf-8-sig") as f:
            linhas = list(csv.reader(f, delimiter=";"))
        self.assertEqual(linhas[0][:3], ["id", "associado_id", "associado__nome"])
        self.assertEqual(linhas[1][2], "Ana")
        self.assertEqual(linhas[1][6], "40.00")

    def test_exportar_dados_escapa_texto_que_vira_formula(self):
        """Texto livre sai com apóstrofo; valores e quantidades saem intactos."""
        ana = fabrica.associado(
            '=HYPERLINK("http://exemplo.invalid";"clique")', contato="+55 38 99999-0000", endereco="-Rua A",
        )
        Cobranca.objects.create(associado=ana, tipo="MENSALIDADE", competencia=date(2026, 6, 1), valor=Decimal("40"))
        call_command("exportar_dados", "--destino", str(self.pasta), stdout=io.StringIO())

        def ler(nome):
            with (self.pasta / nome).open(encoding="utf-8-sig") as f:
                linhas = list(csv.reader(f, delimiter=";"))
            return [dict(zip(linhas[0], l)) for l in linhas[1:]]

        associado = ler("associados.csv")[0]
        self.assertEqual(associado["nome"], '\'=HYPERLINK("http://exemplo.invalid";"clique")')
        self.assertEqual(associado["contato"], "'+55 38 99999-0000")
        self.assertEqual(associado["endereco"], "'-Rua A")
        self.assertEqual(associado["valor_mensalidade"], "40.00")
        cobranca = ler("cobrancas.csv")[0]
        self.assertEqual(cobranca["associado__nome"], '\'=HYPERLINK("http://exemplo.invalid";"clique")')
        self.assertEqual(cobranca["valor"], "40.00")


class LoginEmTodasAsTelasTests(TestCase):
    ROTAS = [
        ("core:painel", []), ("core:configuracoes", []),
        ("associados:lista", []), ("associados:novo", []), ("associados:detalhe", [1]), ("associados:editar", [1]),
        ("energia:passo1", []), ("energia:passo2", []), ("energia:passo3", []), ("energia:concluido", []),
        ("cobrancas:lista", []), ("despesas:lista", []), ("despesas:nova", []), ("despesas:editar", [1]),
        ("relatorios:financeiro", []),
    ]
    ROTAS_POST = [
        ("associados:inativar", [1]), ("associados:reativar", [1]), ("energia:cancelar", []),
        ("cobrancas:pagar", [1]), ("cobrancas:lote", []), ("cobrancas:gerar_mensais", []),
        ("despesas:excluir", [1]),
    ]

    def test_sem_sessao_tudo_redireciona_para_login(self):
        for nome, args in self.ROTAS:
            resp = self.client.get(reverse(nome, args=args))
            self.assertEqual(resp.status_code, 302, nome)
            self.assertTrue(resp.url.startswith(reverse("login")), nome)
        for nome, args in self.ROTAS_POST:
            resp = self.client.post(reverse(nome, args=args))
            self.assertEqual(resp.status_code, 302, nome)
            self.assertTrue(resp.url.startswith(reverse("login")), nome)

    def test_scripts_do_servidor_usam_fim_de_linha_lf(self):
        scripts = sorted(RAIZ.glob("*.sh"))
        self.assertTrue(scripts)
        for script in scripts:
            with self.subTest(script=script.name):
                self.assertNotIn(b"\r\n", script.read_bytes())
