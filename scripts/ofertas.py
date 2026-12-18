#!/usr/bin/env python3
"""
Cria ofertas no offers.json a partir dos seus links de afiliado da Shopee.

Coloque um link por linha em novas_ofertas.txt (ex.: https://s.shopee.com.br/5AhtdWCVeW)
e faça o commit. A GitHub Action roda este script, que para cada link:

  1. segue o link curto até a página do produto e tira dele o shopId e o itemId;
  2. consulta a API oficial de afiliados da Shopee (productOfferV2) para pegar
     título, preço e imagem;
  3. acrescenta a oferta no offers.json com o SEU link de afiliado em urlOffer.

A imagem entra como link da Shopee e logo em seguida o scripts/imagens.py a baixa,
converte para WebP e hospeda aqui no repositório.

Precisa dos segredos SHOPEE_APP_ID e SHOPEE_APP_SECRET (painel de afiliado →
Open API), cadastrados em Settings → Secrets and variables → Actions.
Links que falharem continuam no arquivo, com o motivo num comentário.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OFFERS = ROOT / "offers.json"
QUEUE = ROOT / "novas_ofertas.txt"

API_URL = "https://open-api.affiliate.shopee.com.br/graphql"
USER_AGENT = "Mozilla/5.0 (Achadinhos offers bot)"

# Formatos de URL de produto da Shopee: /loja/SHOP/ITEM, /product/SHOP/ITEM e nome-i.SHOP.ITEM
PRODUCT_PATTERNS = (
    re.compile(r"-i\.(\d+)\.(\d+)"),
    re.compile(r"/product/(\d+)/(\d+)"),
    re.compile(r"shopee\.com\.br/[^/?#]+/(\d+)/(\d+)"),
)

QUERY = """
query ($shopId: Int64, $itemId: Int64) {
  productOfferV2(shopId: $shopId, itemId: $itemId, limit: 1) {
    nodes { itemId shopId productName imageUrl price priceMin priceMax }
  }
}
"""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):  # noqa: D401 - não segue, só lê o Location
        return None


def parse_ids(url: str) -> tuple[int, int] | None:
    for pattern in PRODUCT_PATTERNS:
        match = pattern.search(url)
        if match:
            return int(match.group(1)), int(match.group(2))
    return None


def resolve_product(link: str) -> tuple[int, int]:
    """Segue os redirecionamentos do link curto (sem abrir a página) até achar os ids."""
    ids = parse_ids(link)
    url = link
    opener = urllib.request.build_opener(_NoRedirect)
    for _ in range(5):
        if ids:
            return ids
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            opener.open(request, timeout=20)
            break  # respondeu 200 sem redirecionar
        except urllib.error.HTTPError as error:
            location = error.headers.get("Location")
            if error.code not in (301, 302, 303, 307, 308) or not location:
                raise
            url = urllib.parse.urljoin(url, location)
            ids = parse_ids(url)
    if ids:
        return ids
    raise ValueError("não achei o produto no link")


def query_api(shop_id: int, item_id: int, app_id: str, secret: str) -> dict:
    payload = json.dumps(
        {"query": QUERY, "variables": {"shopId": shop_id, "itemId": item_id}},
        separators=(",", ":"),
    )
    timestamp = str(int(time.time()))
    signature = hashlib.sha256(f"{app_id}{timestamp}{payload}{secret}".encode()).hexdigest()
    request = urllib.request.Request(
        API_URL,
        data=payload.encode(),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"SHA256 Credential={app_id}, Timestamp={timestamp}, Signature={signature}",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        body = json.loads(response.read())
    if body.get("errors"):
        raise RuntimeError(body["errors"][0].get("message", "erro da API"))
    nodes = (body.get("data") or {}).get("productOfferV2", {}).get("nodes") or []
    if not nodes:
        raise LookupError("produto não está no programa de afiliados (ou saiu do ar)")
    return nodes[0]


def format_price(node: dict) -> str:
    raw = node.get("priceMin") or node.get("price")
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return ""
    text = f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {text}"


def main() -> int:
    if not QUEUE.exists():
        print("novas_ofertas.txt não existe: nada a fazer.")
        return 0
    lines = QUEUE.read_text(encoding="utf-8").splitlines()
    links = [line.strip() for line in lines if line.strip() and not line.lstrip().startswith("#")]
    if not links:
        print("Nenhum link novo.")
        return 0

    app_id = os.environ.get("SHOPEE_APP_ID", "").strip()
    secret = os.environ.get("SHOPEE_APP_SECRET", "").strip()
    if not app_id or not secret:
        print("::warning::Cadastre os segredos SHOPEE_APP_ID e SHOPEE_APP_SECRET para criar ofertas.")
        return 0

    offers = json.loads(OFFERS.read_text(encoding="utf-8"))
    known_links = {(o.get("urlOffer") or "").strip() for o in offers}
    next_id = max((int(o.get("id") or 0) for o in offers), default=-1) + 1

    remaining: list[str] = []
    added = 0
    for link in links:
        if link in known_links:
            print(f"Já existe: {link}")
            continue
        try:
            shop_id, item_id = resolve_product(link)
            node = query_api(shop_id, item_id, app_id, secret)
        except Exception as error:  # noqa: BLE001 - mantém o link para tentar de novo
            print(f"::warning::{link}: {error}")
            remaining += [f"# erro: {error}", link]
            continue
        offers.append({
            "id": next_id,
            "offerImage": node.get("imageUrl", ""),
            "offerTitle": (node.get("productName") or "").strip(),
            "urlOffer": link,
            "offerPrice": format_price(node),
        })
        print(f"Oferta {next_id}: {node.get('productName')}")
        known_links.add(link)
        next_id += 1
        added += 1

    OFFERS.write_text(json.dumps(offers, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    header = "# Cole um link de afiliado da Shopee por linha e faça o commit.\n"
    QUEUE.write_text(header + "".join(f"{line}\n" for line in remaining), encoding="utf-8")
    print(f"{added} oferta(s) adicionada(s); {len(remaining) // 2} com erro.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
