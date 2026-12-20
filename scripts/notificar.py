#!/usr/bin/env python3
"""
Manda um push para quem tem o app quando entram ofertas ou cupons novos.

A Action "Atualizar ofertas" roda este script depois de publicar. Ele compara o
offers.json e o cupons.json de antes do push (--base) com os de agora e, se houver
itens novos, envia UMA notificação para o tópico do Firebase Cloud Messaging que o
app assina ("novidades").

- 1 oferta nova: mostra o produto, o preço e a foto; tocar abre a oferta.
- várias ofertas e/ou cupons: um resumo ("15 novos achadinhos chegaram").
- Ponha "[sem push]" na mensagem do commit para não avisar ninguém.

Precisa do segredo FIREBASE_SERVICE_ACCOUNT (o JSON inteiro de uma conta de serviço
do projeto Firebase) em Settings → Secrets and variables → Actions. Sem o segredo,
o script só mostra no log a notificação que mandaria.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOPIC = "novidades"
CHANNEL_ID = "br.com.encontreinashopee"  # canal criado pelo app (strings.xml)
MAX_TITLE = 60


def load_at(ref: str, name: str) -> list:
    """Lê um JSON no commit `ref`; vazio se o arquivo não existia."""
    try:
        raw = subprocess.run(["git", "show", f"{ref}:{name}"], cwd=ROOT, check=True,
                             capture_output=True, text=True).stdout
        return json.loads(raw)
    except (subprocess.CalledProcessError, json.JSONDecodeError):
        return []


def short(text: str, size: int = MAX_TITLE) -> str:
    text = " ".join(text.split())
    return text if len(text) <= size else text[: size - 1].rstrip() + "…"


def novos(base: str):
    old_offers = load_at(base, "offers.json")
    old_coupons = load_at(base, "cupons.json")
    offers = json.loads((ROOT / "offers.json").read_text(encoding="utf-8"))
    coupons = json.loads((ROOT / "cupons.json").read_text(encoding="utf-8"))

    old_offer_keys = {o.get("urlOffer") for o in old_offers} | {str(o.get("id")) for o in old_offers}
    new_offers = [o for o in offers
                  if o.get("urlOffer") not in old_offer_keys and str(o.get("id")) not in old_offer_keys]

    old_coupon_keys = {(c.get("cupom") or "", c.get("title") or "") for c in old_coupons}
    new_coupons = [c for c in coupons if ((c.get("cupom") or ""), (c.get("title") or "")) not in old_coupon_keys]

    new_offers.sort(key=lambda o: int(o.get("id", 0)), reverse=True)  # mais nova primeiro, como no app
    return new_offers, new_coupons


def montar(new_offers: list, new_coupons: list) -> dict | None:
    n, m = len(new_offers), len(new_coupons)
    if not n and not m:
        return None

    image = new_offers[0].get("offerImage") if n else (new_coupons[0].get("imageCupom") if m else None)
    data: dict[str, str] = {}

    if n == 1 and not m:
        o = new_offers[0]
        title = "🔥 Novo achadinho!"
        body = f"{short(o['offerTitle'])} por {o['offerPrice']}. Toque para ver."
        data["url"] = o["urlOffer"]
    elif n and not m:
        title = f"🔥 {n} novos achadinhos chegaram!"
        nomes = ", ".join(short(o["offerTitle"], 32) for o in new_offers[:2])
        body = f"{nomes} e mais {n - 2} ofertas com preço baixo." if n > 2 else f"{nomes}. Corre ver!"
    elif m and not n:
        title = "🎟️ Cupom novo no app!" if m == 1 else f"🎟️ {m} cupons novos no app!"
        body = f"{short(new_coupons[0]['title'], 70)}. Copie e use na hora da compra."
    else:
        title = f"🔥 {n} {'oferta nova' if n == 1 else 'ofertas novas'} e {m} {'cupom' if m == 1 else 'cupons'}!"
        body = f"{short(new_offers[0]['offerTitle'], 40)} e muito mais. Toque para conferir."

    android_notification = {"channel_id": CHANNEL_ID, "icon": "ic_notification", "color": "#F26B00"}
    if image:
        android_notification["image"] = image
    message = {
        "topic": TOPIC,
        "notification": {"title": title, "body": body},
        "android": {"priority": "high", "notification": android_notification},
    }
    if image:
        message["notification"]["image"] = image
    if data:
        message["data"] = data
    return message


def enviar(message: dict) -> None:
    raw = os.environ.get("FIREBASE_SERVICE_ACCOUNT", "").strip()
    if not raw:
        print("Sem o segredo FIREBASE_SERVICE_ACCOUNT: só mostrando o push que seria enviado.")
        print(json.dumps(message, ensure_ascii=False, indent=2))
        return

    from google.oauth2 import service_account
    from google.auth.transport.requests import AuthorizedSession

    info = json.loads(raw)
    creds = service_account.Credentials.from_service_account_info(
        info, scopes=["https://www.googleapis.com/auth/firebase.messaging"])
    url = f"https://fcm.googleapis.com/v1/projects/{info['project_id']}/messages:send"
    resp = AuthorizedSession(creds).post(url, json={"message": message}, timeout=30)
    if resp.status_code != 200:
        print(f"::error::FCM respondeu {resp.status_code}: {resp.text[:500]}")
        sys.exit(1)
    print("Push enviado:", message["notification"]["title"], "|", resp.json().get("name"))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True, help="commit de antes do push (github.event.before)")
    args = ap.parse_args()

    if not args.base or set(args.base) == {"0"}:
        print("Sem commit anterior para comparar: nada a avisar.")
        return
    new_offers, new_coupons = novos(args.base)
    print(f"Novidades: {len(new_offers)} ofertas, {len(new_coupons)} cupons.")
    message = montar(new_offers, new_coupons)
    if message:
        enviar(message)
    else:
        print("Nada novo: nenhum push enviado.")


if __name__ == "__main__":
    main()
