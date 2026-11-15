from django.contrib import messages
from django.shortcuts import redirect, render
from django.views import View

from .forms import ConfiguracaoForm
from .permissoes import TesourariaRequiredMixin
from .models import Configuracao
from .services import numeros_painel


class PainelView(TesourariaRequiredMixin, View):
    def get(self, request):
        return render(request, "core/painel.html", {"n": numeros_painel()})


class ConfiguracoesView(TesourariaRequiredMixin, View):
    template = "core/configuracoes.html"

    def get(self, request):
        form = ConfiguracaoForm(instance=Configuracao.atual())
        return render(request, self.template, {"form": form})

    def post(self, request):
        form = ConfiguracaoForm(request.POST, instance=Configuracao.atual())
        if form.is_valid():
            form.save()
            messages.success(request, "Configurações salvas. Os novos valores valem só para cobranças futuras.")
            return redirect("core:configuracoes")
        return render(request, self.template, {"form": form})
