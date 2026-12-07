"""Carrinho misto, fatia 3a-api-misto (uow-loja-2026-0209): CA-13 e CA-14, atrás da flag limite-proprio-hospedamais.

O HospedaMais segue o limite próprio (5 unidades, R$ 2.000 por pedido, R$ 3.000 por mês) e o RotaJá, o limite comum
(2 unidades, R$ 500 por pedido, R$ 1.000 por mês). Cada gift card é conferido só com os itens dele. O uso do mês do
RotaJá é simulado em R$ 0 para todos os clientes de demonstração. Reaproveita os ajudantes dos testes da fatia 1.
"""
import json
import unittest

from tests.test_limites_hospedamais import (CLIENTE, FLAG, PROIBIDAS, PROMESSAS, ROTA, asc, chamar, item,
                                            limites)

UOW = 'uow-loja-2026-0209'


def rota(qtd, reais):
    """Item de RotaJá."""
    return {'sku': 'rotaja', 'unit_cents': reais * 100, 'quantity': qtd}


class CarrinhoMistoCA13(unittest.TestCase):
    def test_ca_13_cada_gift_card_no_seu_limite(self):
        """uow-loja-2026-0209 CA-13: 3 x R$ 500 de HospedaMais + 1 x R$ 200 de RotaJá: os limites não impedem."""
        r = limites(0, [item(3, 500)], adicionar=rota(1, 200))
        self.assertFalse(r['barrado'])
        self.assertIsNone(r['limite_atingido'])

    def test_ca_13_hospedamais_nao_conta_no_limite_do_rotaja(self):
        """uow-loja-2026-0209 CA-13: 4 x R$ 500 de HospedaMais (R$ 2.000, 4 un.) + 2 x R$ 250 de RotaJá (R$ 500,
        2 un.): cada um está dentro do seu limite, embora a soma passe de 5 unidades e de R$ 2.000."""
        r = limites(0, [item(4, 500), rota(2, 250)])
        self.assertFalse(r['barrado'])
        self.assertIsNone(r['limite_atingido'])

    def test_ca_13_rotaja_nao_conta_no_limite_do_hospedamais(self):
        """uow-loja-2026-0209 CA-13: 4 x R$ 100 de HospedaMais + 2 x R$ 100 de RotaJá, e mais 1 de HospedaMais: o
        HospedaMais chega a 5 unidades (o limite) e não é barrado, embora a soma fosse 7 unidades."""
        r = limites(0, [item(4, 100), rota(2, 100)], adicionar=item(1, 100))
        self.assertFalse(r['barrado'])
        self.assertIsNone(r['limite_atingido'])
        self.assertEqual(r['sku'], 'hospedamais')

    def test_ca_13_o_mes_do_rotaja_comeca_em_zero_para_todo_cliente(self):
        """uow-loja-2026-0209 CA-13 (plano 3a, item 2): o uso do mês do RotaJá é R$ 0 para todos; o HospedaMais do
        mês (R$ 2.500) não entra no RotaJá."""
        r = limites(2500, [rota(2, 250)])
        self.assertFalse(r['barrado'])
        self.assertEqual(r['por_sku']['rotaja']['saldo_mes_cents'], 50000)

    def test_ca_13_por_sku_traz_cada_gift_card_conferido_sem_o_outro(self):
        """uow-loja-2026-0209 CA-13 (plano 3a, item 3): por_sku dá, para cada gift card, o que ainda cabe e os
        saldos contados só com os itens dele."""
        r = limites(0, [item(3, 500)], adicionar=rota(1, 200))
        hosp, rj = r['por_sku']['hospedamais'], r['por_sku']['rotaja']
        self.assertEqual(hosp['ainda_cabe'], {'valor_cents': 50000, 'unidades': 2})
        self.assertEqual(hosp['saldo_pedido_cents'], 50000)
        self.assertEqual(hosp['saldo_mes_cents'], 150000)
        self.assertEqual(hosp['limite_que_restringe'], 'pedido')
        self.assertEqual(rj['ainda_cabe'], {'valor_cents': 30000, 'unidades': 1})
        self.assertEqual(rj['saldo_pedido_cents'], 30000)
        self.assertEqual(rj['saldo_mes_cents'], 80000)
        self.assertEqual(rj['limite_que_restringe'], 'pedido')


class CarrinhoMistoCA14(unittest.TestCase):
    def barrado(self):
        # 3 x R$ 500 de HospedaMais (dentro do limite próprio) + 2 x R$ 100 de RotaJá, e mais 1 x R$ 100 de RotaJá
        return limites(0, [item(3, 500), rota(2, 100)], adicionar=rota(1, 100))

    def test_ca_14_limite_comum_do_rotaja_barra_o_rotaja(self):
        """uow-loja-2026-0209 CA-14: o terceiro RotaJá leva o RotaJá a 3 unidades (limite comum: 2) e R$ 300: barra
        pelas unidades, com limite 2 e nada disponível."""
        r = self.barrado()
        self.assertTrue(r['barrado'])
        self.assertEqual(r['sku'], 'rotaja')
        self.assertEqual(r['limite_atingido'], {'tipo': 'unidades', 'limite': 2, 'disponivel': 0})

    def test_ca_14_hospedamais_nao_e_a_causa_do_bloqueio(self):
        """uow-loja-2026-0209 CA-14: o HospedaMais segue conferido no limite próprio e o bloqueio não é dele."""
        r = self.barrado()
        hosp, rj = r['por_sku']['hospedamais'], r['por_sku']['rotaja']
        self.assertEqual(hosp['ainda_cabe'], {'valor_cents': 50000, 'unidades': 2})
        self.assertEqual(hosp['saldo_pedido_cents'], 50000)
        self.assertEqual(hosp['saldo_mes_cents'], 150000)
        self.assertEqual(hosp['limite_que_restringe'], 'pedido')
        self.assertEqual(rj['ainda_cabe']['unidades'], 0)
        self.assertEqual(rj['saldo_pedido_cents'], 20000)
        self.assertEqual(rj['saldo_mes_cents'], 70000)
        self.assertEqual(rj['limite_que_restringe'], 'unidades')

    def test_ca_14_mensagem_do_rotaja(self):
        """uow-loja-2026-0209 CA-14 (plano 3a, item 4): a mensagem cita o RotaJá, o limite (2 unidades), o que fazer
        e não cita o HospedaMais, risco, fraude ou antifraude, nem promete a compra."""
        r = self.barrado()
        texto = asc(r['mensagem'])
        self.assertIn('rotaja', texto)
        self.assertNotIn('hospedamais', texto)
        self.assertIn('unidade', texto)
        self.assertIn('2', texto)
        self.assertIn('diminuir', texto)
        self.assertIn('quantidade', texto)
        self.assertNotIn('esperar', texto)
        for palavra in PROIBIDAS:
            self.assertNotIn(palavra, texto)
        for promessa in PROMESSAS:
            self.assertNotIn(promessa, texto)
        # nada na resposta inteira, fora o SKU, liga o bloqueio ao HospedaMais
        self.assertNotIn('hospedamais', asc(json.dumps(r['limite_atingido'])))

    def test_ca_14_barra_pelo_pedido_do_rotaja(self):
        """uow-loja-2026-0209 CA-14: o limite comum de valor também vale: 1 x R$ 300 + 1 x R$ 300 de RotaJá passa de
        R$ 500 por pedido, e a mensagem fala do pedido e do RotaJá."""
        r = limites(0, [item(1, 100), rota(1, 300)], adicionar=rota(1, 300))
        self.assertTrue(r['barrado'])
        self.assertEqual(r['limite_atingido'], {'tipo': 'pedido', 'limite': 50000, 'disponivel': 20000})
        texto = asc(r['mensagem'])
        self.assertIn('rotaja', texto)
        self.assertNotIn('hospedamais', texto)
        for palavra in PROIBIDAS:
            self.assertNotIn(palavra, texto)


class ContratoDoPlano(unittest.TestCase):
    CAMPOS_POR_SKU = {'ainda_cabe', 'saldo_pedido_cents', 'saldo_mes_cents', 'limite_que_restringe'}

    def test_sku_e_o_do_add_quando_ha_add(self):
        """uow-loja-2026-0209 plano 3a, item 3: 'sku' é o SKU do add, quando houver."""
        self.assertEqual(limites(0, [item(1, 100)], adicionar=rota(1, 100))['sku'], 'rotaja')
        self.assertEqual(limites(0, [rota(1, 100)], adicionar=item(1, 100))['sku'], 'hospedamais')

    def test_sku_sem_add_e_hospedamais(self):
        """uow-loja-2026-0209 plano 3a, item 3: sem add, 'sku' é 'hospedamais', como hoje."""
        self.assertEqual(limites(0, [item(2, 500)])['sku'], 'hospedamais')
        self.assertEqual(limites(0, [item(1, 100), rota(1, 100)])['sku'], 'hospedamais')

    def test_por_sku_tem_um_gift_card_do_carrinho_e_do_add(self):
        """uow-loja-2026-0209 plano 3a, item 3: por_sku traz cada gift card do carrinho e do add, com os 4 campos."""
        r = limites(0, [item(1, 100)], adicionar=rota(1, 100))
        self.assertEqual(set(r['por_sku']), {'hospedamais', 'rotaja'})
        for sku, dados in r['por_sku'].items():
            with self.subTest(sku=sku):
                self.assertEqual(set(dados), self.CAMPOS_POR_SKU)
                self.assertEqual(set(dados['ainda_cabe']), {'valor_cents', 'unidades'})

    def test_por_sku_so_tem_os_gift_cards_presentes(self):
        """uow-loja-2026-0209 plano 3a, item 3: um carrinho só de RotaJá não traz o HospedaMais em por_sku."""
        r = limites(0, [rota(1, 100)])
        self.assertEqual(set(r['por_sku']), {'rotaja'})
        r = limites(0, [item(1, 100)])
        self.assertEqual(set(r['por_sku']), {'hospedamais'})

    def test_rotaja_so_com_o_limite_comum(self):
        """uow-loja-2026-0209 plano 3a, item 1: RotaJá sozinho, 1 x R$ 200: cabem 1 un. e R$ 300 no pedido (R$ 500),
        R$ 800 no mês (R$ 1.000)."""
        rj = limites(0, [rota(1, 200)])['por_sku']['rotaja']
        self.assertEqual(rj['ainda_cabe'], {'valor_cents': 30000, 'unidades': 1})
        self.assertEqual(rj['saldo_pedido_cents'], 30000)
        self.assertEqual(rj['saldo_mes_cents'], 80000)
        self.assertEqual(rj['limite_que_restringe'], 'pedido')

    def test_por_sku_do_hospedamais_traz_o_mes_do_cliente(self):
        """uow-loja-2026-0209 plano 3a, item 1: o mês do cliente (R$ 1.500) conta só no HospedaMais."""
        r = limites(1500, [item(2, 500), rota(1, 100)])
        self.assertEqual(r['por_sku']['hospedamais']['saldo_mes_cents'], 50000)
        self.assertEqual(r['por_sku']['hospedamais']['limite_que_restringe'], 'mes')
        self.assertEqual(r['por_sku']['rotaja']['saldo_mes_cents'], 90000)


class Compatibilidade(unittest.TestCase):
    """Plano 3a, item 3: para um carrinho só de HospedaMais, os campos de hoje têm os mesmos valores da fatia 1."""

    # (mês, itens, add, resposta de hoje). A mensagem é a de hoje (texto ainda provisório).
    CASOS = {
        'CA-02': (0, [item(2, 500)], None, {
            'ainda_cabe': {'valor_cents': 100000, 'unidades': 3}, 'saldo_pedido_cents': 100000,
            'saldo_mes_cents': 200000, 'limite_que_restringe': 'pedido', 'barrado': False,
            'limite_atingido': None, 'mensagem': 'Ainda cabem R$ 1.000 e 3 unidades neste pedido.'}),
        'CA-03': (1500, [item(2, 500)], None, {
            'ainda_cabe': {'valor_cents': 50000, 'unidades': 3}, 'saldo_pedido_cents': 100000,
            'saldo_mes_cents': 50000, 'limite_que_restringe': 'mes', 'barrado': False,
            'limite_atingido': None, 'mensagem': 'Ainda cabem R$ 500 e 3 unidades neste mês.'}),
        'CA-04': (0, [item(5, 50)], None, {
            'ainda_cabe': {'valor_cents': 175000, 'unidades': 0}, 'saldo_pedido_cents': 175000,
            'saldo_mes_cents': 275000, 'limite_que_restringe': 'unidades', 'barrado': False,
            'limite_atingido': None,
            'mensagem': 'Não cabem mais unidades neste pedido. O valor que ainda cabe é R$ 1.750.'}),
        'CA-07': (0, [item(3, 500)], item(2, 500), {
            'ainda_cabe': {'valor_cents': 0, 'unidades': 0}, 'saldo_pedido_cents': 0,
            'saldo_mes_cents': 50000, 'limite_que_restringe': 'pedido', 'barrado': True,
            'limite_atingido': {'tipo': 'pedido', 'limite': 200000, 'disponivel': 50000},
            'mensagem': 'Limite do pedido atingido: o limite é de R$ 2.000 por pedido e ainda cabem R$ 500. '
                        'Você pode diminuir a quantidade ou o valor.'}),
        'CA-08': (2500, [item(2, 500)], None, {
            'ainda_cabe': {'valor_cents': 0, 'unidades': 3}, 'saldo_pedido_cents': 100000,
            'saldo_mes_cents': 0, 'limite_que_restringe': 'mes', 'barrado': True,
            'limite_atingido': {'tipo': 'mes', 'limite': 300000, 'disponivel': 50000},
            'mensagem': 'Limite do mês atingido: o limite é de R$ 3.000 por mês e ainda cabem R$ 500 neste mês. '
                        'Você pode diminuir o valor ou esperar o próximo mês.'}),
        'CA-09': (0, [item(4, 50)], item(2, 50), {
            'ainda_cabe': {'valor_cents': 170000, 'unidades': 0}, 'saldo_pedido_cents': 170000,
            'saldo_mes_cents': 270000, 'limite_que_restringe': 'unidades', 'barrado': True,
            'limite_atingido': {'tipo': 'unidades', 'limite': 5, 'disponivel': 1},
            'mensagem': 'Limite de unidades atingido: o limite é de 5 unidades por pedido e ainda cabe 1 unidade. '
                        'Você pode diminuir a quantidade.'}),
    }

    def test_campos_de_hoje_nao_mudam_para_carrinho_so_de_hospedamais(self):
        """uow-loja-2026-0209 plano 3a, item 3 (compatibilidade): com só HospedaMais, os campos de hoje são os da
        fatia 1, e a resposta ganha 'sku' e 'por_sku'."""
        for nome, (mes, itens, adicionar, esperado) in self.CASOS.items():
            with self.subTest(caso=nome):
                r = limites(mes, itens, adicionar=adicionar)
                for campo, valor in esperado.items():
                    self.assertEqual(r[campo], valor, campo)
                self.assertEqual(r['sku'], 'hospedamais')
                self.assertIn('hospedamais', r['por_sku'])

    def test_por_sku_do_hospedamais_repete_os_campos_de_hoje(self):
        """uow-loja-2026-0209 plano 3a, item 3: com só HospedaMais, por_sku['hospedamais'] bate com os campos de hoje."""
        for nome, (mes, itens, adicionar, esperado) in self.CASOS.items():
            with self.subTest(caso=nome):
                dados = limites(mes, itens, adicionar=adicionar)['por_sku']['hospedamais']
                self.assertEqual(dados['ainda_cabe'], esperado['ainda_cabe'])
                self.assertEqual(dados['saldo_pedido_cents'], esperado['saldo_pedido_cents'])
                self.assertEqual(dados['saldo_mes_cents'], esperado['saldo_mes_cents'])
                self.assertEqual(dados['limite_que_restringe'], esperado['limite_que_restringe'])


class FlagDesligada(unittest.TestCase):
    def test_com_a_flag_desligada_o_carrinho_misto_responde_404(self):
        """uow-loja-2026-0209 plano 3a: sem a flag, a rota não existe, nem para o carrinho misto."""
        corpo = {'customer_id': CLIENTE[0], 'items': [item(3, 500), rota(2, 100)], 'add': rota(1, 100)}
        for flags in ('', 'cupom-primeira-compra'):
            status, _ = chamar(ROTA, corpo, flags)
            self.assertEqual(status, 404)

    def test_com_a_flag_ligada_o_carrinho_misto_responde_200(self):
        """uow-loja-2026-0209 plano 3a: com a flag, o carrinho com RotaJá é aceito pela rota (sku conhecido)."""
        corpo = {'customer_id': CLIENTE[0], 'items': [item(3, 500), rota(2, 100)]}
        status, _ = chamar(ROTA, corpo, FLAG)
        self.assertEqual(status, 200)


if __name__ == '__main__':
    unittest.main()
