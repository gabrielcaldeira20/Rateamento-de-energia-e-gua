"""Quem pode usar as telas do sistema.

Hoje há um único usuário, o tesoureiro, que é superusuário (criado pelo createsuperuser)
e por isso já tem is_staff=True. Qualquer outra conta, mesmo ativa e com senha, é recusada:
uma conta criada no admin "só para consulta" não enxerga CPFs, telefones nem cobranças.

Se um dia houver mais de um papel, defina TESOURARIA_GRUPO no settings com o nome de um
grupo do Django: os membros desse grupo também passam a ter acesso, sem precisar de is_staff.
"""
from django.conf import settings
from django.contrib.auth.mixins import UserPassesTestMixin


def tem_acesso_tesouraria(usuario):
    if not (usuario.is_authenticated and usuario.is_active):
        return False
    if usuario.is_staff:
        return True
    grupo = getattr(settings, "TESOURARIA_GRUPO", None)
    return bool(grupo) and usuario.groups.filter(name=grupo).exists()


class TesourariaRequiredMixin(UserPassesTestMixin):
    """Use no lugar de LoginRequiredMixin em toda view do sistema.

    Sem login: redireciona para a tela de login, como antes.
    Logado sem permissão: 403 (acesso negado).
    """

    def test_func(self):
        return tem_acesso_tesouraria(self.request.user)
