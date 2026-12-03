"""Limites próprios do HospedaMais (uow-loja-2026-0209, fatia 1). Atrás da flag limite-proprio-hospedamais.

O sistema de limites da empresa não existe nesta organização: o uso do mês é uma tabela fixa e simulada de clientes
fictícios. Valores em centavos. Os textos das mensagens ficam todos aqui e são provisórios até o PO revisar.
"""

SKU = 'hospedamais'
MAX_UNIDADES = 5
MAX_PEDIDO_CENTS = 200000
MAX_MES_CENTS = 300000

# customer_id fictício -> já comprado no mês, em centavos (simulado)
USO_MES_CENTS = {
    'c-mes-0': 0,
    'c-mes-1000': 100000,
    'c-mes-1200': 120000,
    'c-mes-1500': 150000,
    'c-mes-2000': 200000,
    'c-mes-2500': 250000,
}

# Textos provisórios. Nenhum fala de risco, de análise de fraude nem promete a compra.
MSG_SALDO = {
    'pedido': 'Ainda cabem {valor} e {unidades} neste pedido.',
    'mes': 'Ainda cabem {valor} e {unidades} neste mês.',
}
MSG_SALDO_SEM_UNIDADES = 'Não cabem mais unidades neste pedido. O valor que ainda cabe é {valor}.'
MSG_BARRADO = {
    'pedido': 'Limite do pedido atingido: o limite é de {limite} por pedido e ainda cabem {disponivel}. '
              'Você pode diminuir a quantidade ou o valor.',
    'mes': 'Limite do mês atingido: o limite é de {limite} por mês e ainda cabem {disponivel} neste mês. '
           'Você pode diminuir o valor ou esperar o próximo mês.',
    'unidades': 'Limite de unidades atingido: o limite é de {limite} unidades por pedido e '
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


def _soma(itens):
    itens = [i for i in itens if i.sku == SKU]
    return sum(i.quantity for i in itens), sum(i.quantity * i.unit_cents for i in itens)


def avaliar(customer_id, items, add=None):
    """Confere o HospedaMais contra o limite próprio. Outros SKUs não entram (carrinho misto é a fatia 3).

    A tentativa é o item `add`, se houver; sem ele, é o próprio carrinho. O resto conta como já usado.
    """
    if customer_id not in USO_MES_CENTS:
        raise ClienteDesconhecido('cliente desconhecido')
    mes = USO_MES_CENTS[customer_id]
    cart_un, cart_cents = _soma(items)
    if add is not None:
        add_un, add_cents = _soma([add])
        base_un, base_cents = cart_un, cart_cents
    else:
        add_un, add_cents = cart_un, cart_cents
        base_un, base_cents = 0, 0
    total_un = base_un + add_un
    total_cents = base_cents + add_cents

    saldo_pedido = MAX_PEDIDO_CENTS - total_cents
    saldo_mes = MAX_MES_CENTS - mes - total_cents
    unidades = MAX_UNIDADES - total_un

    estouros = {}
    if unidades < 0:
        estouros['unidades'] = (MAX_UNIDADES, MAX_UNIDADES - base_un)
    if saldo_pedido < 0 or saldo_mes < 0:
        # Dois limites de valor: fala do que tem menos saldo (DEC-09); empate fica com o pedido.
        disp_pedido = max(0, MAX_PEDIDO_CENTS - base_cents)
        disp_mes = max(0, MAX_MES_CENTS - mes - base_cents)
        if saldo_pedido < 0 and (saldo_mes >= 0 or disp_pedido <= disp_mes):
            estouros['pedido'] = (MAX_PEDIDO_CENTS, disp_pedido)
        else:
            estouros['mes'] = (MAX_MES_CENTS, disp_mes)

    ainda_valor = max(0, min(saldo_pedido, saldo_mes))
    ainda_un = max(0, unidades)
    atingido = None
    if estouros:
        # Unidades e valor juntos: fala das unidades, pois diminuir o valor não resolve (plano).
        tipo = 'unidades' if 'unidades' in estouros else next(iter(estouros))
        limite, disponivel = estouros[tipo]
        atingido = {'tipo': tipo, 'limite': limite, 'disponivel': disponivel}
        fmt = (lambda v: str(v)) if tipo == 'unidades' else reais
        if tipo == 'unidades':
            mensagem = MSG_BARRADO[tipo].format(limite=limite, cabe=_cabe_unidades(disponivel))
        else:
            mensagem = MSG_BARRADO[tipo].format(limite=fmt(limite), disponivel=fmt(disponivel))
        restringe = tipo
    else:
        if ainda_un == 0:
            restringe = 'unidades'
            mensagem = MSG_SALDO_SEM_UNIDADES.format(valor=reais(ainda_valor))
        else:
            restringe = 'pedido' if saldo_pedido <= saldo_mes else 'mes'
            mensagem = MSG_SALDO[restringe].format(valor=reais(ainda_valor), unidades=_unidades(ainda_un))

    return {
        'ainda_cabe': {'valor_cents': ainda_valor, 'unidades': ainda_un},
        'saldo_pedido_cents': max(0, saldo_pedido),
        'saldo_mes_cents': max(0, saldo_mes),
        'limite_que_restringe': restringe,
        'barrado': atingido is not None,
        'limite_atingido': atingido,
        'mensagem': mensagem,
    }
