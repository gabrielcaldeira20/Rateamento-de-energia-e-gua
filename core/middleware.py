from django.utils.cache import add_never_cache_headers


class SemCacheParaLogadoMiddleware:
    """Cache-Control: no-store em toda resposta para usuário logado.

    Sem isto, depois do logout o botão "voltar" do navegador pode mostrar telas com
    nomes, telefones e CPFs guardadas no cache. Vale também para os arquivos exportados
    (CSV e PDF) e para os redirecionamentos.

    Respostas para quem não está logado (login, página de bloqueio, redirecionamento
    para o login) não são alteradas aqui.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        usuario = getattr(request, "user", None)
        if usuario is not None and usuario.is_authenticated:
            add_never_cache_headers(response)
        return response
