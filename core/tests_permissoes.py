"""Toda tela do sistema exige o TesourariaRequiredMixin (is_staff ou o grupo configurado)."""
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase, override_settings
from django.urls import URLPattern, URLResolver, get_resolver, reverse

from core import fabrica
from core.permissoes import TesourariaRequiredMixin

# Únicas rotas fora do mixin: as telas de entrada e saída. O admin tem a própria
# checagem de is_staff do Django e é tratado à parte.
PUBLICAS = {"login", "logout"}
NAMESPACES_PROPRIOS = {"admin"}


def rotas(padroes=None, namespace=None):
    """(nome completo, padrão) de cada rota do projeto, descendo pelos include()."""
    for padrao in get_resolver().url_patterns if padroes is None else padroes:
        if isinstance(padrao, URLResolver):
            ns = padrao.namespace or namespace
            if ns in NAMESPACES_PROPRIOS:
                continue
            yield from rotas(padrao.url_patterns, ":".join(filter(None, [namespace, padrao.namespace])) or None)
        elif isinstance(padrao, URLPattern):
            nome = f"{namespace}:{padrao.name}" if namespace else padrao.name
            yield nome, padrao


def rotas_protegidas():
    return [(nome, p) for nome, p in rotas() if nome not in PUBLICAS]


def url_de(nome, padrao):
    """URL de exemplo da rota, com 1 em cada parâmetro (<int:pk> etc.)."""
    return reverse(nome, kwargs={k: 1 for k in padrao.pattern.converters})


class VarreduraDeRotasTests(TestCase):
    def test_toda_rota_usa_o_tesouraria_required_mixin(self):
        sem_mixin = []
        for nome, padrao in rotas_protegidas():
            classe = getattr(padrao.callback, "view_class", None)
            if classe is None or not issubclass(classe, TesourariaRequiredMixin):
                sem_mixin.append(f"{nome} ({padrao.lookup_str})")
        self.assertEqual(sem_mixin, [], "Rotas sem TesourariaRequiredMixin. Adicione o mixin à view.")

    def test_a_varredura_encontra_as_telas(self):
        """Garante que o teste acima não passa por engano com uma lista vazia."""
        nomes = {nome for nome, _ in rotas_protegidas()}
        self.assertGreaterEqual(len(nomes), 24)
        for esperado in ("core:painel", "associados:detalhe", "relatorios:exportar", "cobrancas:pagar"):
            self.assertIn(esperado, nomes)
        self.assertNotIn("login", nomes)

    def test_rotas_publicas_existem(self):
        """Se login ou logout mudarem de nome, a lista PUBLICAS precisa acompanhar."""
        nomes = {nome for nome, _ in rotas()}
        self.assertTrue(PUBLICAS <= nomes)


class AcessoTests(TestCase):
    def test_usuario_comum_logado_recebe_403_em_todas_as_telas(self):
        self.client.force_login(get_user_model().objects.create_user("consulta", password="senha-forte-123"))
        for nome, padrao in rotas_protegidas():
            url = url_de(nome, padrao)
            with self.subTest(rota=nome):
                self.assertEqual(self.client.get(url).status_code, 403)
                self.assertEqual(self.client.post(url).status_code, 403)

    def test_anonimo_continua_indo_para_o_login(self):
        for nome, padrao in rotas_protegidas():
            url = url_de(nome, padrao)
            with self.subTest(rota=nome):
                resp = self.client.get(url)
                self.assertEqual(resp.status_code, 302)
                self.assertTrue(resp.url.startswith(reverse("login")))

    def test_staff_nao_e_barrado(self):
        self.client.force_login(fabrica.tesoureiro())
        for nome, padrao in rotas_protegidas():
            with self.subTest(rota=nome):
                self.assertNotEqual(self.client.get(url_de(nome, padrao)).status_code, 403)

    def test_superusuario_entra(self):
        """O tesoureiro de produção foi criado pelo createsuperuser."""
        admin = get_user_model().objects.create_superuser("admin", password="senha-forte-123")
        self.assertTrue(admin.is_staff)
        self.client.force_login(admin)
        self.assertEqual(self.client.get(reverse("associados:lista")).status_code, 200)

    def test_pagina_de_acesso_negado_sem_menu(self):
        self.client.force_login(get_user_model().objects.create_user("consulta", password="senha-forte-123"))
        resp = self.client.get(reverse("associados:lista"))
        self.assertContains(resp, "Acesso negado", status_code=403)
        self.assertNotContains(resp, reverse("cobrancas:lista"), status_code=403)


class GrupoTesourariaTests(TestCase):
    """Estrutura para o futuro: hoje TESOURARIA_GRUPO é None e só is_staff entra."""

    def setUp(self):
        self.usuario = get_user_model().objects.create_user("auxiliar", password="senha-forte-123")
        self.usuario.groups.add(Group.objects.create(name="Tesouraria"))
        self.client.force_login(self.usuario)

    def test_sem_configuracao_grupo_nao_da_acesso(self):
        self.assertEqual(self.client.get(reverse("core:painel")).status_code, 403)

    @override_settings(TESOURARIA_GRUPO="Tesouraria")
    def test_com_configuracao_membro_do_grupo_entra(self):
        self.assertEqual(self.client.get(reverse("core:painel")).status_code, 200)

    @override_settings(TESOURARIA_GRUPO="Outro")
    def test_grupo_errado_nao_entra(self):
        self.assertEqual(self.client.get(reverse("core:painel")).status_code, 403)
