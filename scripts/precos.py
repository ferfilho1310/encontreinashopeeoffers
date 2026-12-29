#!/usr/bin/env python3
"""
Confere os preços do offers.json com a API oficial de afiliados da Shopee.

Roda uma vez por dia pela Action "Conferir preços" e só mexe em offerPrice.
  - Mudança normal: atualiza o preço.
  - Mudança muito grande (mais que o dobro ou menos que a metade): não mexe e
    avisa no resumo, porque costuma ser troca de variação ou de anúncio.
  - Produto fora do programa ou com erro: não mexe e avisa no resumo.

O shopId e o itemId de cada link ficam guardados em scripts/produtos_ids.json, para
o link de afiliado ser aberto só uma vez, e não todo dia.

Precisa dos segredos SHOPEE_APP_ID e SHOPEE_APP_SECRET.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time

from ofertas import OFFERS, ROOT, format_price, query_api, resolve_product

IDS = ROOT / "scripts" / "produtos_ids.json"
LIMITE = 2.0  # acima do dobro ou abaixo da metade, só avisa
PAUSA = 0.5  # segundos entre consultas


def parse_price(text: str) -> float | None:
    match = re.search(r"\d[\d.]*(?:,\d+)?", text or "")
    if not match:
        return None
    return float(match.group(0).replace(".", "").replace(",", "."))


def main() -> int:
    app_id = os.environ.get("SHOPEE_APP_ID", "").strip()
    secret = os.environ.get("SHOPEE_APP_SECRET", "").strip()
    if not app_id or not secret:
        print("::warning::Cadastre os segredos SHOPEE_APP_ID e SHOPEE_APP_SECRET para conferir os preços.")
        return 0

    offers = json.loads(OFFERS.read_text(encoding="utf-8"))
    ids = json.loads(IDS.read_text(encoding="utf-8")) if IDS.exists() else {}
    changed, suspicious, failed = [], [], []

    for offer in offers:
        link = (offer.get("urlOffer") or "").strip()
        label = f"{offer.get('id')} - {(offer.get('offerTitle') or '')[:60]}"
        try:
            if link not in ids:
                ids[link] = list(resolve_product(link))
            new = format_price(query_api(*ids[link], app_id, secret))
            new_value = parse_price(new)
            if not new_value:
                raise ValueError("a API não informou o preço")
        except Exception as error:  # noqa: BLE001 - um item com erro não para os outros
            failed.append(f"{label}: {error}")
            continue
        finally:
            time.sleep(PAUSA)
        old = offer.get("offerPrice") or ""
        old_value = parse_price(old)
        if old_value == new_value:
            continue
        line = f"{label}: {old or 'sem preço'} → {new}"
        if old_value and not 1 / LIMITE <= new_value / old_value <= LIMITE:
            suspicious.append(line)
            continue
        offer["offerPrice"] = new
        changed.append(line)

    if changed:
        OFFERS.write_text(json.dumps(offers, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    current = {(o.get("urlOffer") or "").strip() for o in offers}
    ids = {link: value for link, value in ids.items() if link in current}
    IDS.write_text(json.dumps(ids, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    report = [f"## Preços: {len(offers)} ofertas conferidas"]
    for title, lines in (
        ("Atualizados", changed),
        ("Mudança grande, confira à mão", suspicious),
        ("Não deu para conferir", failed),
    ):
        report.append(f"\n### {title}: {len(lines)}")
        report += [f"- {line}" for line in lines]
    text = "\n".join(report)
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
            summary.write(text + "\n")

    # Se nada funcionou, o problema é a chave ou a API: a execução falha para você ser avisado.
    return 1 if offers and len(failed) == len(offers) else 0


if __name__ == "__main__":
    sys.exit(main())
