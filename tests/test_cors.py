"""CORS da API para a origem da tela, fatia 2b-cors (uow-loja-2026-0209), atrás da flag limite-proprio-hospedamais.

Chama o app ASGI direto, com CHECKOUT_FLAGS definido a cada chamada. Sem critério CA no pedido: um teste por
comportamento da seção "2b · CORS" do plano.
"""
import asyncio
import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from checkout.app import app  # noqa: E402

UOW = 'uow-loja-2026-0209'
FLAG = 'limite-proprio-hospedamais'
ORIGEM_TELA = 'https://d7l4qmbm9b7jt.cloudfront.net'
OUTRA_ORIGEM = 'https://exemplo.invalid'
CORPO = {'customer_id': 'c-1', 'items': [{'sku': 'sku-1', 'unit_cents': 1990, 'quantity': 2}]}


def chamar(method, path, body=None, origem=None, flags='', pedido_cors=False):
    """Chama o app. Devolve (status, cabeçalhos em minúsculas, corpo em bytes).

    `pedido_cors`: acrescenta os cabeçalhos de um preflight (método POST e content-type).
    """
    resposta = {}

    async def run():
        raw = json.dumps(body).encode() if body is not None else b''
        headers = [(b'content-type', b'application/json'), (b'content-length', str(len(raw)).encode())]
        if origem:
            headers.append((b'origin', origem.encode()))
        if pedido_cors:
            headers += [(b'access-control-request-method', b'POST'),
                        (b'access-control-request-headers', b'content-type')]
        scope = {'type': 'http', 'asgi': {'version': '3.0'}, 'http_version': '1.1', 'scheme': 'http',
                 'method': method, 'path': path, 'raw_path': path.encode(), 'query_string': b'',
                 'root_path': '', 'server': ('t', 80), 'client': ('t', 1), 'headers': headers}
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
                resposta['headers'] = {k.decode().lower(): v.decode() for k, v in msg['headers']}
            elif msg['type'] == 'http.response.body':
                resposta['corpo'] = resposta.get('corpo', b'') + msg.get('body', b'')

        await app(scope, receive, send)

    with mock.patch.dict(os.environ, {'CHECKOUT_FLAGS': flags}):
        asyncio.run(run())
    return resposta['status'], resposta['headers'], resposta.get('corpo', b'')


def preflight(origem, flags=FLAG):
    return chamar('OPTIONS', '/carrinho/limites', origem=origem, flags=flags, pedido_cors=True)


def com_cabecalho_cors(headers):
    return sorted(k for k in headers if k.startswith('access-control-'))


class CorsComFlagLigada(unittest.TestCase):
    def test_preflight_da_origem_da_tela_libera_post_e_content_type(self):
        """uow-loja-2026-0209 2b-cors: com a flag ligada, o preflight da origem da tela recebe a origem, POST e content-type."""
        status, h, _ = preflight(ORIGEM_TELA)
        self.assertIn(status, (200, 204))
        self.assertEqual(h.get('access-control-allow-origin'), ORIGEM_TELA)
        self.assertIn('POST', h.get('access-control-allow-methods', '').upper())
        self.assertIn('content-type', h.get('access-control-allow-headers', '').lower())

    def test_resposta_do_post_para_a_origem_da_tela_traz_o_cabecalho(self):
        """uow-loja-2026-0209 2b-cors: com a flag ligada, o POST vindo da origem da tela recebe a origem no cabeçalho."""
        status, h, _ = chamar('POST', '/carrinho/total', CORPO, origem=ORIGEM_TELA, flags=FLAG)
        self.assertEqual(status, 200)
        self.assertEqual(h.get('access-control-allow-origin'), ORIGEM_TELA)

    def test_origem_liberada_e_so_a_da_tela_nao_curinga(self):
        """uow-loja-2026-0209 2b-cors: com a flag ligada, o valor liberado é a origem da tela, nunca '*'."""
        _, h, _ = chamar('POST', '/carrinho/total', CORPO, origem=ORIGEM_TELA, flags=FLAG)
        self.assertNotEqual(h.get('access-control-allow-origin'), '*')

    def test_outra_origem_nao_recebe_cabecalho_de_cors(self):
        """uow-loja-2026-0209 2b-cors: com a flag ligada, outra origem não recebe Access-Control-Allow-Origin (POST e preflight)."""
        _, h_post, _ = chamar('POST', '/carrinho/total', CORPO, origem=OUTRA_ORIGEM, flags=FLAG)
        self.assertNotIn('access-control-allow-origin', h_post)
        _, h_pre, _ = preflight(OUTRA_ORIGEM)
        self.assertNotIn('access-control-allow-origin', h_pre)

    def test_sem_origem_nao_ha_cabecalho_de_cors(self):
        """uow-loja-2026-0209 2b-cors: com a flag ligada, chamada sem Origin não recebe cabeçalho de CORS."""
        _, h, _ = chamar('POST', '/carrinho/total', CORPO, flags=FLAG)
        self.assertEqual(com_cabecalho_cors(h), [])

    def test_cors_nao_muda_o_resultado_da_api(self):
        """uow-loja-2026-0209 2b-cors: com a flag ligada, o corpo e o status do POST são os mesmos com e sem Origin."""
        sem = chamar('POST', '/carrinho/total', CORPO, flags=FLAG)
        com = chamar('POST', '/carrinho/total', CORPO, origem=ORIGEM_TELA, flags=FLAG)
        self.assertEqual((sem[0], sem[2]), (com[0], com[2]))


class CorsComFlagDesligada(unittest.TestCase):
    def test_flag_desligada_origem_da_tela_nao_recebe_cabecalho_de_cors(self):
        """uow-loja-2026-0209 2b-cors: com a flag desligada, nenhum cabeçalho de CORS, nem para a origem da tela."""
        for flags in ('', 'cupom-primeira-compra'):
            with self.subTest(flags=flags):
                _, h_post, _ = chamar('POST', '/carrinho/total', CORPO, origem=ORIGEM_TELA, flags=flags)
                self.assertEqual(com_cabecalho_cors(h_post), [])
                _, h_get, _ = chamar('GET', '/health', origem=ORIGEM_TELA, flags=flags)
                self.assertEqual(com_cabecalho_cors(h_get), [])

    def test_flag_desligada_preflight_nao_libera_nada(self):
        """uow-loja-2026-0209 2b-cors: com a flag desligada, o preflight da origem da tela não recebe cabeçalho de CORS."""
        _, h, _ = preflight(ORIGEM_TELA, flags='')
        self.assertEqual(com_cabecalho_cors(h), [])

    def test_flag_desligada_o_total_do_carrinho_nao_muda(self):
        """uow-loja-2026-0209 2b-cors: com a flag desligada, o total do carrinho é o de hoje (2 x 1990 = 3980)."""
        status, _, corpo = chamar('POST', '/carrinho/total', CORPO, origem=ORIGEM_TELA, flags='')
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(corpo)['total_cents'], 3980)


if __name__ == '__main__':
    unittest.main()
