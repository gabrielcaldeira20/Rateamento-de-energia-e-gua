"""Funções de apoio à segurança do login."""


def ip_do_cliente(request):
    """IP de quem está acessando, para o limite de tentativas de login (django-axes).

    Em produção o Django só recebe requisições do Caddy, então REMOTE_ADDR é sempre o
    IP do contêiner do Caddy. O IP real chega no cabeçalho X-Forwarded-For.

    O Caddy não confia no X-Forwarded-For que vem do navegador: ele grava ali o IP que
    de fato abriu a conexão. Se um dia houver outro proxy confiável na frente (trusted_proxies),
    o Caddy acrescenta o IP no fim da lista. Por isso usamos o último item: é sempre o que
    o Caddy viu, e o visitante não consegue forjá-lo.

    Sem o cabeçalho (desenvolvimento local, testes), vale REMOTE_ADDR.
    """
    encaminhado = request.META.get("HTTP_X_FORWARDED_FOR", "")
    ips = [ip.strip() for ip in encaminhado.split(",") if ip.strip()]
    if ips:
        return ips[-1]
    return request.META.get("REMOTE_ADDR")
