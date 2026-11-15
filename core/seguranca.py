"""Funções de apoio à segurança: login e exportação em CSV."""

# Caracteres que fazem o Excel/LibreOffice tratar a célula como fórmula.
INICIO_DE_FORMULA = ("=", "+", "-", "@", "\t", "\r", "\n")


def texto_csv(texto):
    """Célula de TEXTO segura para abrir no Excel (injeção de fórmula / CSV injection).

    Um nome cadastrado como =HYPERLINK("http://...";"clique") viraria uma fórmula ativa ao
    abrir o CSV. O apóstrofo na frente faz a planilha mostrar o texto como texto.

    Use só em colunas de texto livre (nome, descrição, observação, endereço...). Nunca em
    colunas de valor: um saldo negativo começa com "-" e precisa continuar sendo número.
    """
    texto = "" if texto is None else str(texto)
    if texto.startswith(INICIO_DE_FORMULA):
        return "'" + texto
    return texto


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
