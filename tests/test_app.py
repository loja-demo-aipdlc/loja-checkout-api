"""Testes da API sobre o artefato publicado: rodam contra a imagem em execução (CHECKOUT_URL).

O workflow de build sobe a imagem pelo digest e roda estes testes de fora dela, sem escrita no registro
(CORE-14, CORE-35). Sem CHECKOUT_URL, ficam de fora.
"""
import json
import os
import unittest
import urllib.error
import urllib.request

URL = os.environ.get('CHECKOUT_URL')


def call(path, body=None):
    req = urllib.request.Request(URL + path, method='POST' if body is not None else 'GET',
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)


@unittest.skipUnless(URL, 'CHECKOUT_URL não definido: testes da imagem em execução')
class Api(unittest.TestCase):
    def test_health_com_as_flags_desligadas(self):
        status, body = call('/health')
        self.assertEqual(status, 200)
        self.assertEqual(body['flags'], {'cupom-primeira-compra': False, 'limite-proprio-hospedamais': False})

    def test_limites_do_hospedamais_nao_existem_com_a_flag_desligada(self):
        """uow-loja-2026-0209: sem a flag, a rota de limites responde 404."""
        status, _ = call('/carrinho/limites', {'customer_id': 'c-mes-0', 'items': [
            {'sku': 'hospedamais', 'unit_cents': 50000, 'quantity': 2}]})
        self.assertEqual(status, 404)

    def test_sem_cabecalho_de_cors_com_a_flag_desligada(self):
        """uow-loja-2026-0209 2b-cors: sem a flag, a origem da tela não recebe cabeçalho de CORS (nem no preflight)."""
        origem = 'https://d7l4qmbm9b7jt.cloudfront.net'
        pedidos = [
            ('GET', '/health', {'Origin': origem}, None),
            ('POST', '/carrinho/total', {'Origin': origem, 'Content-Type': 'application/json'},
             json.dumps({'customer_id': 'c-1', 'items': [{'sku': 'sku-1', 'unit_cents': 1990}]}).encode()),
            ('OPTIONS', '/carrinho/total', {'Origin': origem, 'Access-Control-Request-Method': 'POST',
                                            'Access-Control-Request-Headers': 'content-type'}, None),
        ]
        for method, path, headers, data in pedidos:
            with self.subTest(method=method, path=path):
                req = urllib.request.Request(URL + path, method=method, data=data, headers=headers)
                try:
                    with urllib.request.urlopen(req, timeout=5) as r:
                        recebidos = r.headers
                except urllib.error.HTTPError as e:
                    recebidos = e.headers
                self.assertEqual([k for k in recebidos if k.lower().startswith('access-control-')], [])

    def test_imagem_traz_o_lambda_web_adapter(self):
        # Roda dentro da imagem: a mesma imagem (mesmo digest) precisa servir no Lambda
        self.assertTrue(os.access('/opt/extensions/lambda-adapter', os.X_OK))

    def test_total_sem_cupom(self):
        status, body = call('/carrinho/total', {'customer_id': 'c-1', 'items': [
            {'sku': 'sku-1', 'unit_cents': 1990, 'quantity': 2}, {'sku': 'sku-2', 'unit_cents': 500}]})
        self.assertEqual((status, body['total_cents']), (200, 4480))

    def test_cupom_de_primeira_compra_nao_existe_com_a_flag_desligada(self):
        status, _ = call('/carrinho/total', {'customer_id': 'c-1', 'coupons': ['PRIMEIRA10'], 'first_purchase': True,
                                             'items': [{'sku': 'sku-1', 'unit_cents': 10000}]})
        self.assertEqual(status, 422)


if __name__ == '__main__':
    unittest.main()
