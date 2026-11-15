"""Limite de tentativas de login (django-axes): 5 falhas por usuário e IP bloqueiam por 15 minutos."""
from datetime import timedelta

from axes.models import AccessAttempt
from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase
from django.urls import reverse

from core.seguranca import ip_do_cliente

SENHA = "senha-forte-123"


class LimiteDeTentativasTests(TestCase):
    def setUp(self):
        get_user_model().objects.create_superuser("tesoureiro", "t@exemplo.org", SENHA)

    def tentar(self, senha, url="login", ip="203.0.113.10"):
        return self.client.post(
            reverse(url), {"username": "tesoureiro", "password": senha}, HTTP_X_FORWARDED_FOR=ip,
        )

    def errar(self, vezes, **kwargs):
        for _ in range(vezes):
            self.tentar("errada", **kwargs)

    def passar_o_tempo(self, minutos):
        """Recua o horário das tentativas registradas, como se os minutos tivessem passado."""
        for tentativa in AccessAttempt.objects.all():
            tentativa.attempt_time -= timedelta(minutes=minutos)
            tentativa.save()

    def test_quatro_falhas_ainda_deixam_entrar(self):
        self.errar(4)
        resp = self.tentar(SENHA)
        self.assertRedirects(resp, reverse("core:painel"))

    def test_bloqueia_apos_cinco_falhas_mesmo_com_a_senha_certa(self):
        self.errar(5)
        resp = self.tentar(SENHA)
        self.assertEqual(resp.status_code, 429)
        self.assertContains(resp, "bloqueado", status_code=429)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_desbloqueia_depois_de_15_minutos(self):
        self.errar(5)
        self.passar_o_tempo(14)
        self.assertEqual(self.tentar(SENHA).status_code, 429)
        self.passar_o_tempo(2)  # 16 minutos desde as falhas
        resp = self.tentar(SENHA)
        self.assertRedirects(resp, reverse("core:painel"))

    def test_bloqueio_vale_para_o_admin(self):
        self.errar(5, url="admin:login")
        resp = self.tentar(SENHA, url="admin:login")
        self.assertEqual(resp.status_code, 429)

    def test_falhas_no_login_bloqueiam_tambem_o_admin(self):
        self.errar(5)
        self.assertEqual(self.tentar(SENHA, url="admin:login").status_code, 429)

    def test_bloqueio_e_por_usuario_e_ip(self):
        """Quem erra de propósito em outro IP não tranca o tesoureiro."""
        self.errar(5, ip="198.51.100.7")
        resp = self.tentar(SENHA, ip="203.0.113.10")
        self.assertRedirects(resp, reverse("core:painel"))

    def test_login_certo_zera_o_contador(self):
        self.errar(4)
        self.tentar(SENHA)
        self.client.logout()
        self.errar(4)
        self.assertRedirects(self.tentar(SENHA), reverse("core:painel"))


class IpDoClienteTests(TestCase):
    def setUp(self):
        self.rf = RequestFactory()

    def test_usa_o_x_forwarded_for_definido_pelo_caddy(self):
        req = self.rf.get("/", HTTP_X_FORWARDED_FOR="203.0.113.10", REMOTE_ADDR="172.18.0.4")
        self.assertEqual(ip_do_cliente(req), "203.0.113.10")

    def test_com_varios_ips_usa_o_ultimo(self):
        """O último é o que o Caddy acrescentou; os anteriores podem ter sido forjados."""
        req = self.rf.get("/", HTTP_X_FORWARDED_FOR="1.2.3.4, 203.0.113.10", REMOTE_ADDR="172.18.0.4")
        self.assertEqual(ip_do_cliente(req), "203.0.113.10")

    def test_sem_cabecalho_usa_remote_addr(self):
        req = self.rf.get("/", REMOTE_ADDR="127.0.0.1")
        self.assertEqual(ip_do_cliente(req), "127.0.0.1")
