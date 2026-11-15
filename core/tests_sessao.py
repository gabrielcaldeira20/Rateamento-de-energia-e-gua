"""Sessão de 8 horas, Cache-Control: no-store para quem está logado e senha mínima de 12."""
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.contrib.sessions.models import Session
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from core import fabrica

OITO_HORAS = 8 * 60 * 60
MIDDLEWARE_SEM_O_NOVO = [m for m in settings.MIDDLEWARE if m != "core.middleware.SemCacheParaLogadoMiddleware"]


class CacheControlTests(TestCase):
    def test_pagina_logada_tem_no_store(self):
        self.client.force_login(fabrica.tesoureiro())
        resp = self.client.get(reverse("associados:lista"))
        self.assertEqual(resp.status_code, 200)
        self.assertIn("no-store", resp["Cache-Control"])
        self.assertIn("private", resp["Cache-Control"])

    def test_exportacao_logada_tem_no_store(self):
        self.client.force_login(fabrica.tesoureiro())
        resp = self.client.get(reverse("relatorios:exportar"),
                               {"formato": "csv", "regime": "pagamento", "inicio": "2026-06", "fim": "2026-06"})
        self.assertEqual(resp.status_code, 200)
        self.assertIn("no-store", resp["Cache-Control"])

    def test_redirecionamento_anonimo_nao_ganha_no_store(self):
        resp = self.client.get(reverse("associados:lista"))
        self.assertEqual(resp.status_code, 302)
        self.assertNotIn("no-store", resp.get("Cache-Control", ""))

    def test_pagina_de_bloqueio_nao_ganha_no_store(self):
        get_user_model().objects.create_user("tesoureiro", password="senha-forte-123")
        for _ in range(6):
            resp = self.client.post(reverse("login"), {"username": "tesoureiro", "password": "errada"})
        self.assertEqual(resp.status_code, 429)
        self.assertNotIn("no-store", resp.get("Cache-Control", ""))

    def test_middleware_nao_altera_a_pagina_de_login(self):
        """A LoginView do Django já manda no-store por conta própria (never_cache); o middleware não mexe nela."""
        resp_com = self.client.get(reverse("login"))
        with override_settings(MIDDLEWARE=MIDDLEWARE_SEM_O_NOVO):
            resp_sem = self.client.get(reverse("login"))
        self.assertEqual(resp_com.status_code, 200)
        self.assertEqual(resp_com.get("Cache-Control"), resp_sem.get("Cache-Control"))
        self.assertEqual(resp_com.get("Expires") is None, resp_sem.get("Expires") is None)


class SessaoTests(TestCase):
    def setUp(self):
        get_user_model().objects.create_user("tesoureiro", password="senha-forte-123", is_staff=True)
        resp = self.client.post(reverse("login"), {"username": "tesoureiro", "password": "senha-forte-123"})
        self.assertRedirects(resp, reverse("core:painel"))
        self.cookie = resp.cookies[settings.SESSION_COOKIE_NAME]

    def sessao_no_banco(self):
        return Session.objects.get(session_key=self.client.session.session_key)

    def test_cookie_some_ao_fechar_o_navegador(self):
        """Sem Max-Age nem Expires, o navegador apaga o cookie quando é fechado."""
        self.assertEqual(self.cookie["max-age"], "")
        self.assertEqual(self.cookie["expires"], "")

    def test_sessao_expira_em_8_horas(self):
        self.assertEqual(self.client.session.get_expiry_age(), OITO_HORAS)
        restante = self.sessao_no_banco().expire_date - timezone.now()
        self.assertAlmostEqual(restante.total_seconds(), OITO_HORAS, delta=60)

    def test_depois_de_8_horas_sem_uso_volta_para_o_login(self):
        Session.objects.filter(pk=self.sessao_no_banco().pk).update(
            expire_date=timezone.now() - timedelta(seconds=1),
        )
        resp = self.client.get(reverse("core:painel"))
        self.assertRedirects(resp, f"{reverse('login')}?next=/")

    def test_cada_requisicao_renova_as_8_horas(self):
        Session.objects.filter(pk=self.sessao_no_banco().pk).update(
            expire_date=timezone.now() + timedelta(minutes=5),
        )
        self.assertEqual(self.client.get(reverse("core:painel")).status_code, 200)
        restante = self.sessao_no_banco().expire_date - timezone.now()
        self.assertAlmostEqual(restante.total_seconds(), OITO_HORAS, delta=60)


class SenhaMinimaTests(TestCase):
    def test_senha_nova_com_menos_de_12_caracteres_e_recusada(self):
        with self.assertRaises(ValidationError):
            validate_password("Xq7#mPz2wL!")  # 11 caracteres
        validate_password("Xq7#mPz2wL!a")  # 12 caracteres

    def test_senha_antiga_curta_continua_entrando(self):
        """O validador só vale na criação/troca: quem já tem senha curta não é barrado no login."""
        usuario = get_user_model().objects.create_user("antigo", is_staff=True)
        usuario.set_password("curta-8c")  # set_password não passa pelos validadores
        usuario.save()
        resp = self.client.post(reverse("login"), {"username": "antigo", "password": "curta-8c"})
        self.assertRedirects(resp, reverse("core:painel"))
