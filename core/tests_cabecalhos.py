"""CSP e Permissions-Policy do Caddyfile, e SRI nas tags de CDN dos templates.

Os cabeçalhos são enviados pelo Caddy, não pelo Django; por isso o teste lê o Caddyfile.
"""
import re
from pathlib import Path
from urllib.parse import urlparse

from django.test import SimpleTestCase

RAIZ = Path(__file__).resolve().parent.parent
CADDYFILE = (RAIZ / "Caddyfile").read_text(encoding="utf-8")
TAG_EXTERNA = re.compile(r"<(script|link)\b[^>]*?(?:src|href)=\"(https?://[^\"]+)\"[^>]*>", re.S)


def cabecalho(nome):
    achado = re.search(rf'^\s*{re.escape(nome)}\s+"([^"]*)"\s*$', CADDYFILE, re.M)
    if not achado:
        raise AssertionError(f"{nome} não encontrado no Caddyfile")
    return achado.group(1)


def csp():
    diretivas = {}
    for parte in cabecalho("Content-Security-Policy").split(";"):
        nome, *valores = parte.split()
        diretivas[nome] = valores
    return diretivas


def tags_externas():
    """(arquivo, tipo, url, tag) de cada <script>/<link> que carrega algo de fora do site."""
    for arquivo in sorted(RAIZ.glob("**/templates/**/*.html")):
        if ".venv" in arquivo.parts:
            continue
        for tag in TAG_EXTERNA.finditer(arquivo.read_text(encoding="utf-8")):
            yield arquivo.relative_to(RAIZ).as_posix(), tag.group(1), tag.group(2), tag.group(0)


class SriTests(SimpleTestCase):
    def test_encontra_as_4_tags_de_cdn(self):
        self.assertEqual(len(list(tags_externas())), 4)

    def test_toda_tag_de_cdn_tem_integrity_e_crossorigin(self):
        for arquivo, _, url, tag in tags_externas():
            with self.subTest(arquivo=arquivo, url=url):
                self.assertRegex(tag, r'integrity="sha(256|384|512)-[A-Za-z0-9+/]+=*"')
                self.assertIn('crossorigin="anonymous"', tag)


class CspTests(SimpleTestCase):
    def test_diretivas_pedidas(self):
        d = csp()
        self.assertEqual(d["default-src"], ["'self'"])
        self.assertEqual(d["frame-ancestors"], ["'none'"])
        self.assertEqual(d["form-action"], ["'self'"])
        self.assertEqual(d["object-src"], ["'none'"])
        self.assertEqual(d["base-uri"], ["'self'"])
        self.assertEqual(d["img-src"], ["'self'", "data:"])
        for nome in ("script-src", "style-src", "font-src"):
            self.assertIn("'self'", d[nome])
            self.assertIn("https://cdn.jsdelivr.net", d[nome])

    def test_csp_permite_todo_recurso_externo_dos_templates(self):
        d = csp()
        for arquivo, tipo, url, _ in tags_externas():
            origem = f"https://{urlparse(url).netloc}"
            diretiva = "script-src" if tipo == "script" else "style-src"
            with self.subTest(arquivo=arquivo, url=url):
                self.assertIn(origem, d[diretiva])

    def test_sem_curingas_perigosos(self):
        for nome, valores in csp().items():
            with self.subTest(diretiva=nome):
                self.assertNotIn("*", valores)
                self.assertNotIn("'unsafe-eval'", valores)
                self.assertNotIn("http:", valores)


class PermissionsPolicyTests(SimpleTestCase):
    def test_desliga_sensores_e_recursos_nao_usados(self):
        politica = dict(item.strip().split("=") for item in cabecalho("Permissions-Policy").split(","))
        for recurso in ("camera", "microphone", "geolocation", "accelerometer", "gyroscope", "magnetometer", "usb"):
            with self.subTest(recurso=recurso):
                self.assertEqual(politica.get(recurso), "()")
