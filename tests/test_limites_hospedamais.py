"""Critérios de limites-hospedamais.feature, fatia 1 (uow-loja-2026-0209), com a flag ligada e desligada.

Chama o app ASGI direto, sem dependência nova. Clientes fictícios: o número no id é o que já foi comprado no mês,
em reais (tabela fixa e simulada do app).
"""
import asyncio
import json
import os
import sys
import unittest
import unicodedata
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from checkout.app import app  # noqa: E402

UOW = 'uow-loja-2026-0209'
FLAG = 'limite-proprio-hospedamais'
ROTA = '/carrinho/limites'

# customer_id fictício -> já comprado no mês (R$): 0, 1.000, 1.200, 1.500, 2.000 e 2.500
CLIENTE = {0: 'c-mes-0', 1000: 'c-mes-1000', 1200: 'c-mes-1200', 1500: 'c-mes-1500',
           2000: 'c-mes-2000', 2500: 'c-mes-2500'}

PROIBIDAS = ('risco', 'fraude', 'antifraude', 'analise')
PROMESSAS = ('sera concluid', 'compra garantida', 'garantimos', 'aprovad')


def asc(texto):
    """Minúsculas e sem acento, para procurar palavras."""
    return unicodedata.normalize('NFD', texto.lower()).encode('ascii', 'ignore').decode()


def chamar(path, body=None, flags=''):
    """Chama o app com CHECKOUT_FLAGS=flags. Devolve (status, corpo JSON)."""
    resposta = {}

    async def run():
        raw = json.dumps(body).encode() if body is not None else b''
        scope = {'type': 'http', 'asgi': {'version': '3.0'}, 'http_version': '1.1', 'scheme': 'http',
                 'method': 'POST' if body is not None else 'GET', 'path': path, 'raw_path': path.encode(),
                 'query_string': b'', 'root_path': '', 'server': ('t', 80), 'client': ('t', 1),
                 'headers': [(b'content-type', b'application/json'), (b'content-length', str(len(raw)).encode())]}
        entregue = False

        async def receive():
            nonlocal entregue
            if not entregue:
                entregue = True
                return {'type': 'http.request', 'body': raw, 'more_body': False}
            return {'type': 'http.disconnect'}

        async def send(msg):
            if msg['type'] == 'http.response.start':
                resposta['status'] = msg['status']
            elif msg['type'] == 'http.response.body':
                resposta['corpo'] = resposta.get('corpo', b'') + msg.get('body', b'')

        await app(scope, receive, send)

    with mock.patch.dict(os.environ, {'CHECKOUT_FLAGS': flags}):
        asyncio.run(run())
    return resposta['status'], json.loads(resposta['corpo'])


def item(qtd, reais):
    return {'sku': 'hospedamais', 'unit_cents': reais * 100, 'quantity': qtd}


def limites(mes, itens, adicionar=None, flags=FLAG):
    """POST /carrinho/limites com a flag ligada. `mes`: R$ já comprado no mês."""
    corpo = {'customer_id': CLIENTE[mes], 'items': itens}
    if adicionar is not None:
        corpo['add'] = adicionar
    status, resp = chamar(ROTA, corpo, flags)
    assert status == 200, (status, resp)
    return resp


class SaldoNoCarrinho(unittest.TestCase):
    def test_ca_02_cabe_limitado_pelo_pedido(self):
        """uow-loja-2026-0209 CA-02: 2 x R$ 500, nada no mês: cabem R$ 1.000 e 3 unidades; o pedido restringe."""
        r = limites(0, [item(2, 500)])
        self.assertEqual(r['ainda_cabe'], {'valor_cents': 100000, 'unidades': 3})
        self.assertEqual(r['saldo_mes_cents'], 200000)
        self.assertEqual(r['saldo_pedido_cents'], 100000)
        self.assertEqual(r['limite_que_restringe'], 'pedido')
        self.assertFalse(r['barrado'])

    def test_ca_03_cabe_limitado_pelo_mes(self):
        """uow-loja-2026-0209 CA-03: R$ 1.500 no mês, 2 x R$ 500: cabem R$ 500 e 3 unidades; o mês restringe."""
        r = limites(1500, [item(2, 500)])
        self.assertEqual(r['ainda_cabe'], {'valor_cents': 50000, 'unidades': 3})
        self.assertEqual(r['saldo_pedido_cents'], 100000)
        self.assertEqual(r['saldo_mes_cents'], 50000)
        self.assertEqual(r['limite_que_restringe'], 'mes')
        self.assertFalse(r['barrado'])

    def test_ca_04_cabe_limitado_pelas_unidades(self):
        """uow-loja-2026-0209 CA-04: 5 x R$ 50: não cabem mais unidades; sobram R$ 1.750 no pedido."""
        r = limites(0, [item(5, 50)])
        self.assertEqual(r['ainda_cabe']['unidades'], 0)
        self.assertEqual(r['saldo_pedido_cents'], 175000)
        self.assertEqual(r['limite_que_restringe'], 'unidades')

    def test_ca_05_saldo_nao_mostra_risco_nem_antifraude(self):
        """uow-loja-2026-0209 CA-05: a mensagem de saldo não fala de risco nem de análise antifraude."""
        for mes, itens in ((0, [item(2, 500)]), (1500, [item(2, 500)]), (0, [item(5, 50)])):
            r = limites(mes, itens)
            texto = asc(json.dumps(r, ensure_ascii=False))
            self.assertTrue(r['mensagem'])
            for palavra in PROIBIDAS:
                self.assertNotIn(palavra, texto)

    def test_ca_06_saldo_nao_promete_a_compra(self):
        """uow-loja-2026-0209 CA-06: com saldo no pedido e no mês, o texto não promete que a compra conclui."""
        r = limites(0, [item(2, 500)])
        texto = asc(r['mensagem'])
        self.assertFalse(r['barrado'])
        for promessa in PROMESSAS:
            self.assertNotIn(promessa, texto)
        for palavra in PROIBIDAS:
            self.assertNotIn(palavra, texto)


class BloqueioDizQualLimite(unittest.TestCase):
    def assert_sem_risco(self, r):
        texto = asc(json.dumps(r, ensure_ascii=False))
        for palavra in PROIBIDAS:
            self.assertNotIn(palavra, texto)

    def test_ca_07_bloqueio_pelo_pedido(self):
        """uow-loja-2026-0209 CA-07: 3 x R$ 500 + 2 x R$ 500: barra pelo pedido; limite R$ 2.000, resta R$ 500."""
        r = limites(0, [item(3, 500)], adicionar=item(2, 500))
        self.assertTrue(r['barrado'])
        self.assertEqual(r['limite_atingido'], {'tipo': 'pedido', 'limite': 200000, 'disponivel': 50000})
        self.assertTrue(r['mensagem'])
        self.assert_sem_risco(r)

    def test_ca_08_bloqueio_pelo_mes(self):
        """uow-loja-2026-0209 CA-08: R$ 2.500 no mês e 2 x R$ 500: barra pelo mês; limite R$ 3.000, resta R$ 500."""
        r = limites(2500, [item(2, 500)])
        self.assertTrue(r['barrado'])
        self.assertEqual(r['limite_atingido'], {'tipo': 'mes', 'limite': 300000, 'disponivel': 50000})
        self.assert_sem_risco(r)

    def test_ca_09_bloqueio_pelas_unidades(self):
        """uow-loja-2026-0209 CA-09: 4 x R$ 50 + 2 x R$ 50: barra pelas unidades; limite 5, resta 1."""
        r = limites(0, [item(4, 50)], adicionar=item(2, 50))
        self.assertTrue(r['barrado'])
        self.assertEqual(r['limite_atingido'], {'tipo': 'unidades', 'limite': 5, 'disponivel': 1})
        self.assert_sem_risco(r)


class LimitesExatosSaoAceitos(unittest.TestCase):
    def test_ca_10_exatamente_5_unidades(self):
        """uow-loja-2026-0209 CA-10: 5 x R$ 100 (R$ 500) não é barrado."""
        r = limites(0, [item(5, 100)])
        self.assertFalse(r['barrado'])
        self.assertIsNone(r['limite_atingido'])

    def test_ca_11_exatamente_2000_no_pedido(self):
        """uow-loja-2026-0209 CA-11: 4 x R$ 500 (R$ 2.000) não é barrado."""
        r = limites(0, [item(4, 500)])
        self.assertFalse(r['barrado'])
        self.assertIsNone(r['limite_atingido'])

    def test_ca_12_mes_chega_a_exatamente_3000(self):
        """uow-loja-2026-0209 CA-12: R$ 2.000 no mês + 2 x R$ 500 leva o mês a R$ 3.000 e não é barrado."""
        r = limites(2000, [item(2, 500)])
        self.assertFalse(r['barrado'])
        self.assertIsNone(r['limite_atingido'])
        self.assertEqual(r['saldo_mes_cents'], 0)


class OQueFazer(unittest.TestCase):
    def test_ca_15_orientacao_no_limite_do_pedido(self):
        """uow-loja-2026-0209 CA-15: no limite do pedido, diminuir quantidade ou valor, sem mandar esperar."""
        r = limites(0, [item(3, 500)], adicionar=item(2, 500))
        texto = asc(r['mensagem'])
        self.assertEqual(r['limite_atingido']['tipo'], 'pedido')
        self.assertIn('diminuir', texto)
        self.assertIn('quantidade', texto)
        self.assertIn('valor', texto)
        self.assertNotIn('esperar', texto)
        self.assertNotIn('proximo mes', texto)
        for palavra in PROIBIDAS:
            self.assertNotIn(palavra, texto)

    def test_ca_16_orientacao_no_limite_do_mes(self):
        """uow-loja-2026-0209 CA-16: no limite do mês, a mensagem diz que pode esperar o próximo mês."""
        r = limites(2500, [item(2, 500)])
        texto = asc(r['mensagem'])
        self.assertEqual(r['limite_atingido']['tipo'], 'mes')
        self.assertIn('esperar', texto)
        self.assertIn('proximo mes', texto)
        for palavra in PROIBIDAS:
            self.assertNotIn(palavra, texto)


class DoisLimitesJuntos(unittest.TestCase):
    def test_ca_18_dois_limites_fala_do_mes(self):
        """uow-loja-2026-0209 CA-18: R$ 1.200 no mês, R$ 1.600 no carrinho, +R$ 500: fala só do mês (cabem R$ 200)."""
        r = limites(1200, [item(3, 500), item(1, 100)], adicionar=item(1, 500))
        self.assertTrue(r['barrado'])
        self.assertEqual(r['limite_atingido'], {'tipo': 'mes', 'limite': 300000, 'disponivel': 20000})
        texto = asc(r['mensagem'])
        self.assertIn('diminuir', texto)
        self.assertIn('valor', texto)
        self.assertIn('esperar', texto)
        self.assertNotIn('pedido', texto)
        self.assertNotIn('400', texto)
        for palavra in PROIBIDAS:
            self.assertNotIn(palavra, texto)


class FlagDesligada(unittest.TestCase):
    CORPO = {'customer_id': CLIENTE[0], 'items': [item(2, 500)]}

    def test_com_a_flag_desligada_a_rota_responde_404(self):
        """uow-loja-2026-0209: sem a flag, a rota de limites não existe."""
        for flags in ('', 'cupom-primeira-compra'):
            status, _ = chamar(ROTA, self.CORPO, flags)
            self.assertEqual(status, 404)

    def test_com_a_flag_desligada_o_total_do_carrinho_nao_muda(self):
        """uow-loja-2026-0209: sem a flag, o total do carrinho é o de hoje."""
        corpo = {'customer_id': 'c-1', 'items': [
            {'sku': 'sku-1', 'unit_cents': 1990, 'quantity': 2}, {'sku': 'sku-2', 'unit_cents': 500}]}
        status, resp = chamar('/carrinho/total', corpo)
        self.assertEqual((status, resp['total_cents']), (200, 4480))

    def test_a_flag_esta_registrada_e_desligada_por_padrao(self):
        """uow-loja-2026-0209: /health lista a flag, desligada sem CHECKOUT_FLAGS e ligada com ela."""
        _, desligada = chamar('/health')
        self.assertIs(desligada['flags'][FLAG], False)
        _, ligada = chamar('/health', flags=FLAG)
        self.assertIs(ligada['flags'][FLAG], True)


if __name__ == '__main__':
    unittest.main()
