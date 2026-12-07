"""Limites do HospedaMais e do RotaJá (uow-loja-2026-0209, fatias 1 e 3a). Atrás da flag limite-proprio-hospedamais.

O sistema de limites da empresa não existe nesta organização: o uso do mês é uma tabela fixa e simulada de clientes
fictícios. Valores em centavos. Os textos das mensagens ficam todos aqui e são provisórios até o PO revisar.
"""

SKU = 'hospedamais'
MAX_UNIDADES = 5
MAX_PEDIDO_CENTS = 200000
MAX_MES_CENTS = 300000

# Limite por gift card (fatia 3a). O HospedaMais tem limite próprio; o RotaJá segue o limite comum (RN-01 e RN-02).
# 'nome' identifica o gift card nas mensagens; vazio no HospedaMais, cujas mensagens não mudam.
LIMITES = {
    'hospedamais': {'unidades': MAX_UNIDADES, 'pedido': MAX_PEDIDO_CENTS, 'mes': MAX_MES_CENTS, 'nome': ''},
    'rotaja': {'unidades': 2, 'pedido': 50000, 'mes': 100000, 'nome': 'RotaJá'},
}

# customer_id fictício -> já comprado no mês de HospedaMais, em centavos (simulado)
USO_MES_CENTS = {
    'c-mes-0': 0,
    'c-mes-1000': 100000,
    'c-mes-1200': 120000,
    'c-mes-1500': 150000,
    'c-mes-2000': 200000,
    'c-mes-2500': 250000,
}

# Textos provisórios. Nenhum fala de risco, de análise de fraude nem promete a compra.
# {gc} é vazio no HospedaMais e traz o nome do gift card nos outros (" de RotaJá", " do RotaJá").
MSG_SALDO = {
    'pedido': 'Ainda cabem {valor} e {unidades}{gc} neste pedido.',
    'mes': 'Ainda cabem {valor} e {unidades}{gc} neste mês.',
}
MSG_SALDO_SEM_UNIDADES = 'Não cabem mais unidades{gc} neste pedido. O valor que ainda cabe é {valor}.'
MSG_BARRADO = {
    'pedido': 'Limite do pedido{gc} atingido: o limite é de {limite} por pedido e ainda cabem {disponivel}. '
              'Você pode diminuir a quantidade ou o valor.',
    'mes': 'Limite do mês{gc} atingido: o limite é de {limite} por mês e ainda cabem {disponivel} neste mês. '
           'Você pode diminuir o valor ou esperar o próximo mês.',
    'unidades': 'Limite de unidades{gc} atingido: o limite é de {limite} unidades por pedido e '
                '{cabe}. Você pode diminuir a quantidade.',
}


class ClienteDesconhecido(ValueError):
    pass


def reais(cents):
    inteiro, resto = divmod(cents, 100)
    texto = f'{inteiro:,}'.replace(',', '.')
    return f'R$ {texto},{resto:02d}' if resto else f'R$ {texto}'


def _unidades(n):
    return f'{n} unidade' if n == 1 else f'{n} unidades'


def _cabe_unidades(n):
    if n == 0:
        return 'não cabe mais nenhuma unidade'
    if n == 1:
        return 'ainda cabe 1 unidade'
    return f'ainda cabem {n} unidades'


def _soma(itens, sku):
    itens = [i for i in itens if i.sku == sku]
    return sum(i.quantity for i in itens), sum(i.quantity * i.unit_cents for i in itens)


def _uso_mes(sku, customer_id):
    # O mês do RotaJá é simulado em R$ 0 para todos os clientes de demonstração (plano 3a, item 2).
    return USO_MES_CENTS[customer_id] if sku == SKU else 0


def _avaliar_sku(sku, customer_id, items, add):
    """Confere um gift card só com os itens dele.

    A tentativa é o `add` desse SKU, se houver; senão, o próprio carrinho. O resto conta como já usado.
    """
    lim = LIMITES[sku]
    max_un, max_pedido, max_mes = lim['unidades'], lim['pedido'], lim['mes']
    gc = f" de {lim['nome']}" if lim['nome'] else ''
    gc_do = f" do {lim['nome']}" if lim['nome'] else ''
    mes = _uso_mes(sku, customer_id)
    cart_un, cart_cents = _soma(items, sku)
    if add is not None and add.sku == sku:
        add_un, add_cents = _soma([add], sku)
        base_un, base_cents = cart_un, cart_cents
    else:
        add_un, add_cents = cart_un, cart_cents
        base_un, base_cents = 0, 0
    total_un = base_un + add_un
    total_cents = base_cents + add_cents

    saldo_pedido = max_pedido - total_cents
    saldo_mes = max_mes - mes - total_cents
    unidades = max_un - total_un

    estouros = {}
    if unidades < 0:
        estouros['unidades'] = (max_un, max_un - base_un)
    if saldo_pedido < 0 or saldo_mes < 0:
        # Dois limites de valor: fala do que tem menos saldo (DEC-09); empate fica com o pedido.
        disp_pedido = max(0, max_pedido - base_cents)
        disp_mes = max(0, max_mes - mes - base_cents)
        if saldo_pedido < 0 and (saldo_mes >= 0 or disp_pedido <= disp_mes):
            estouros['pedido'] = (max_pedido, disp_pedido)
        else:
            estouros['mes'] = (max_mes, disp_mes)

    ainda_valor = max(0, min(saldo_pedido, saldo_mes))
    ainda_un = max(0, unidades)
    atingido = None
    if estouros:
        # Unidades e valor juntos: fala das unidades, pois diminuir o valor não resolve (plano).
        tipo = 'unidades' if 'unidades' in estouros else next(iter(estouros))
        limite, disponivel = estouros[tipo]
        atingido = {'tipo': tipo, 'limite': limite, 'disponivel': disponivel}
        if tipo == 'unidades':
            mensagem = MSG_BARRADO[tipo].format(gc=gc_do, limite=limite, cabe=_cabe_unidades(disponivel))
        else:
            mensagem = MSG_BARRADO[tipo].format(gc=gc_do, limite=reais(limite), disponivel=reais(disponivel))
        restringe = tipo
    else:
        if ainda_un == 0:
            restringe = 'unidades'
            mensagem = MSG_SALDO_SEM_UNIDADES.format(gc=gc_do, valor=reais(ainda_valor))
        else:
            restringe = 'pedido' if saldo_pedido <= saldo_mes else 'mes'
            mensagem = MSG_SALDO[restringe].format(gc=gc, valor=reais(ainda_valor), unidades=_unidades(ainda_un))

    return {
        'ainda_cabe': {'valor_cents': ainda_valor, 'unidades': ainda_un},
        'saldo_pedido_cents': max(0, saldo_pedido),
        'saldo_mes_cents': max(0, saldo_mes),
        'limite_que_restringe': restringe,
        'barrado': atingido is not None,
        'limite_atingido': atingido,
        'mensagem': mensagem,
    }


_CAMPOS_POR_SKU = ('ainda_cabe', 'saldo_pedido_cents', 'saldo_mes_cents', 'limite_que_restringe')


def avaliar(customer_id, items, add=None):
    """Confere cada gift card do carrinho contra o limite dele, sem contar os outros (CA-13, CA-14).

    Os campos de topo descrevem o gift card de `sku`: o do `add`, se houver; senão, o HospedaMais. `por_sku` traz
    cada gift card presente em `items` ou `add`. SKUs fora de LIMITES ficam fora da rota.
    """
    if customer_id not in USO_MES_CENTS:
        raise ClienteDesconhecido('cliente desconhecido')
    sku = add.sku if add is not None and add.sku in LIMITES else SKU
    presentes = {i.sku for i in [*items, *([add] if add is not None else [])]}
    resposta = _avaliar_sku(sku, customer_id, items, add)
    resposta['sku'] = sku
    resposta['por_sku'] = {}
    for s in LIMITES:
        if s in presentes:
            dados = resposta if s == sku else _avaliar_sku(s, customer_id, items, add)
            resposta['por_sku'][s] = {c: dados[c] for c in _CAMPOS_POR_SKU}
    return resposta
