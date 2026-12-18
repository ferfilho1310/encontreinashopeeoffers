#!/usr/bin/env python3
"""
Confere se os links de afiliado de offers.json e cupons.json ainda funcionam.

Segue os redirecionamentos de cada link curto (s.shopee.com.br) sem abrir a página
do produto e classifica:
  OK          o link leva a um produto (ou, no caso de cupons, a uma página da Shopee);
  QUEBRADO    a Shopee manda para a página de erro (shope.ee/error_page) ou responde 404/410;
  INDEFINIDO  a Shopee não redirecionou (costuma ser bloqueio de robô): confira à mão.
Só gera o relatório: não altera os JSONs.
"""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ofertas import parse_ids  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
# Sem cara de navegador: assim a Shopee responde com o redirecionamento (302) em vez de uma página de JavaScript.
USER_AGENT = "curl/8.5.0"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def follow(link: str) -> tuple[str, int]:
    """Devolve (última URL, último status) seguindo até 6 redirecionamentos."""
    opener = urllib.request.build_opener(_NoRedirect)
    url = link
    for _ in range(6):
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with opener.open(request, timeout=20) as response:
                return url, response.status
        except urllib.error.HTTPError as error:
            location = error.headers.get("Location")
            if error.code in (301, 302, 303, 307, 308) and location:
                url = urllib.parse.urljoin(url, location)
                if parse_ids(url):  # já chegou ao produto: não precisa abrir a página
                    return url, error.code
                continue
            return url, error.code
    return url, 0


def classify(link: str, kind: str) -> tuple[str, str]:
    try:
        final, status = follow(link)
    except Exception as error:  # noqa: BLE001
        return "ERRO", str(error)
    host = urllib.parse.urlparse(final).netloc
    if final == link:
        return "INDEFINIDO", f"sem redirecionamento (HTTP {status})"
    if host.endswith("shope.ee") or "error" in final:
        return "QUEBRADO", final[:120]
    if status in (404, 410):
        return "QUEBRADO", f"HTTP {status}"
    if kind == "oferta":
        ids = parse_ids(final)
        return ("OK", f"shop={ids[0]} item={ids[1]}") if ids else ("QUEBRADO", final[:120])
    return ("OK", final[:120]) if host.endswith("shopee.com.br") else ("QUEBRADO", final[:120])


def main() -> int:
    offers = json.loads((ROOT / "offers.json").read_text(encoding="utf-8"))
    coupons = json.loads((ROOT / "cupons.json").read_text(encoding="utf-8"))
    checks = [("oferta", o["id"], o["urlOffer"]) for o in offers]
    checks += [("cupom", c["id"], c["linkCupom"]) for c in coupons]

    cache: dict[tuple[str, str], tuple[str, str]] = {}
    report = []
    for kind, item_id, link in checks:
        key = (kind, link.strip())
        if key not in cache:
            cache[key] = classify(link.strip(), kind)
        status, detail = cache[key]
        report.append({"tipo": kind, "id": item_id, "link": link, "status": status, "detalhe": detail})
        print(f"{status:9} {kind:6} id={item_id:<4} {link}  {detail}")

    (ROOT / "relatorio_links.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    bad = [r for r in report if r["status"] != "OK"]
    print(f"\n{len(report) - len(bad)} OK, {len(bad)} com problema.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
