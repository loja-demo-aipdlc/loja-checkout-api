"""API HTTP da checkout. Só expõe o carrinho: a regra de preço continua em pricing/ (uow-loja-2026-0201).

Flags vêm do ambiente (CHECKOUT_FLAGS, separadas por vírgula) e, em produção, só mudam pelo plano de release
aprovado no G4 (CORE-20). Sem a variável, todas ficam desligadas.
"""
import os

from fastapi import FastAPI, HTTPException, Request, Response
from pydantic import BaseModel, Field

from . import limits
from .cart import Cart
from .pricing.discount import FLAGS


def flags_from_env():
    on = {f.strip() for f in os.environ.get('CHECKOUT_FLAGS', '').split(',') if f.strip()}
    return {name: name in on for name in FLAGS}


class ItemIn(BaseModel):
    sku: str
    unit_cents: int
    quantity: int = 1


class CartIn(BaseModel):
    customer_id: str
    items: list[ItemIn] = Field(default_factory=list)
    coupons: list[str] = Field(default_factory=list)
    first_purchase: bool = False


class LimitesIn(BaseModel):
    customer_id: str
    items: list[ItemIn] = Field(default_factory=list)
    add: ItemIn | None = None


app = FastAPI(title='loja-checkout-api')

# uow-loja-2026-0209 (2b-cors): CORS só para a origem da tela e só com a flag limite-proprio-hospedamais ligada
ORIGEM_TELA = 'https://d7l4qmbm9b7jt.cloudfront.net'


@app.middleware('http')
async def cors_da_tela(request: Request, call_next):
    liberado = (
        flags_from_env().get('limite-proprio-hospedamais')
        and request.headers.get('origin') == ORIGEM_TELA
    )
    if not liberado:
        return await call_next(request)
    if request.method == 'OPTIONS' and 'access-control-request-method' in request.headers:
        response = Response(status_code=204, headers={
            'Access-Control-Allow-Methods': 'POST',
            'Access-Control-Allow-Headers': 'content-type',
        })
    else:
        response = await call_next(request)
    response.headers['Access-Control-Allow-Origin'] = ORIGEM_TELA
    response.headers['Vary'] = 'Origin'
    return response


@app.get('/health')
def health():
    return {'status': 'ok', 'flags': flags_from_env()}


@app.post('/carrinho/total')
def total(body: CartIn):
    cart = Cart(body.customer_id)
    try:
        for i in body.items:
            cart.add(i.sku, i.unit_cents, i.quantity)
        total_cents = cart.total_cents(body.coupons, body.first_purchase, flags_from_env())
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    return {'subtotal_cents': cart.subtotal_cents(), 'total_cents': total_cents}


@app.post('/carrinho/limites')
async def carrinho_limites(request: Request):
    # uow-loja-2026-0209: atrás da flag limite-proprio-hospedamais; desligada, a rota não existe (404 antes de validar)
    if not flags_from_env().get('limite-proprio-hospedamais'):
        raise HTTPException(status_code=404, detail='Not Found')
    try:
        body = LimitesIn.model_validate(await request.json())
        # mesma regra de Cart.add (unit_cents < 0 ou quantity < 1)
        cart = Cart(body.customer_id)
        for i in [*body.items, *([body.add] if body.add else [])]:
            cart.add(i.sku, i.unit_cents, i.quantity)
        return limits.avaliar(body.customer_id, body.items, body.add)
    except ValueError as e:  # inclui ValidationError, JSON inválido e ClienteDesconhecido
        raise HTTPException(status_code=422, detail=str(e)) from e
