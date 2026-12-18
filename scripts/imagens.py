#!/usr/bin/env python3
"""
Hospeda no próprio repositório as imagens de offers.json e cupons.json.

Duas etapas, rodadas pela GitHub Action (.github/workflows/imagens.yml):

  1) python scripts/imagens.py baixar
     Para cada imagem que ainda não está no repositório (link do Firebase, da Shopee,
     de qualquer site, ou um arquivo enviado para images/inbox/), baixa/lê, converte
     para WebP (no máximo 800 px) e salva em images/<hash>.webp.
     O nome é o hash do conteúdo: a mesma imagem nunca é guardada duas vezes.
     Anota o que trocar em images/.pendentes.json.

  2) python scripts/imagens.py reescrever --ref <sha-do-commit>
     Troca os links nos JSONs pelo endereço da imagem no jsDelivr, fixado no commit
     que contém a imagem (link imutável, com cache permanente na CDN).

Os links continuam absolutos, então versões antigas do app seguem funcionando.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
import urllib.request
from pathlib import Path

from PIL import Image, ImageOps

REPO = "ferfilho1310/encontreinashopeeoffers"
ROOT = Path(__file__).resolve().parent.parent
IMAGES = ROOT / "images"
INBOX = IMAGES / "inbox"
PENDING = IMAGES / ".pendentes.json"

# arquivo JSON -> campo com a imagem
SOURCES = {"offers.json": "offerImage", "cupons.json": "imageCupom"}

# Links que já apontam para imagens deste repositório (não precisam de nada).
HOSTED_PREFIXES = (
    f"https://cdn.jsdelivr.net/gh/{REPO}@",
    f"https://raw.githubusercontent.com/{REPO}/",
)

MAX_SIDE = 800
WEBP_QUALITY = 82
USER_AGENT = "Mozilla/5.0 (Achadinhos image mirror)"


def cdn_url(ref: str, filename: str) -> str:
    return f"https://cdn.jsdelivr.net/gh/{REPO}@{ref}/images/{filename}"


def is_hosted(value: str) -> bool:
    return value.startswith(HOSTED_PREFIXES)


def read_source(value: str) -> bytes:
    """Baixa um link ou lê um arquivo do repositório (ex.: images/inbox/foto.jpg)."""
    if value.startswith(("http://", "https://")):
        request = urllib.request.Request(value, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.read()
    path = (ROOT / value).resolve()
    if ROOT not in path.parents or not path.is_file():
        raise FileNotFoundError(f"arquivo não encontrado no repositório: {value}")
    return path.read_bytes()


def to_webp(data: bytes) -> bytes:
    with Image.open(io.BytesIO(data)) as image:
        image = ImageOps.exif_transpose(image)  # respeita a rotação da foto; descarta EXIF
        image = image.convert("RGBA" if image.mode in ("RGBA", "LA", "P") else "RGB")
        image.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)
        out = io.BytesIO()
        image.save(out, "WEBP", quality=WEBP_QUALITY, method=6)
        return out.getvalue()


def load(name: str) -> list[dict]:
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def save(name: str, items: list[dict]) -> None:
    text = json.dumps(items, ensure_ascii=False, indent=2) + "\n"
    (ROOT / name).write_text(text, encoding="utf-8")


def cmd_baixar() -> int:
    IMAGES.mkdir(exist_ok=True)
    pending: dict[str, str] = {}
    failures: list[str] = []
    converted: dict[str, str] = {}

    for json_name, field in SOURCES.items():
        for item in load(json_name):
            value = (item.get(field) or "").strip()
            if not value or is_hosted(value) or value in pending:
                continue
            try:
                webp = to_webp(read_source(value))
            except Exception as error:  # noqa: BLE001 - registra e segue com as outras
                failures.append(f"{json_name} id={item.get('id')}: {error} ({value[:90]})")
                continue
            filename = hashlib.sha256(webp).hexdigest()[:16] + ".webp"
            target = IMAGES / filename
            if not target.exists():
                target.write_bytes(webp)
            pending[value] = filename
            converted[filename] = value

    if pending:
        PENDING.write_text(json.dumps(pending, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"{len(pending)} imagem(ns) convertida(s), {len(converted)} arquivo(s) únicos.")
    for failure in failures:
        print(f"::warning::Falhou: {failure}")
    return 0


def cmd_reescrever(ref: str) -> int:
    if not PENDING.exists():
        print("Nada pendente.")
        return 0
    pending: dict[str, str] = json.loads(PENDING.read_text(encoding="utf-8"))
    changed = 0
    for json_name, field in SOURCES.items():
        items = load(json_name)
        for item in items:
            value = (item.get(field) or "").strip()
            if value in pending:
                item[field] = cdn_url(ref, pending[value])
                changed += 1
        save(json_name, items)

    # Arquivos enviados para a caixa de entrada já viraram WebP: podem sair.
    for value in pending:
        candidate = (ROOT / value).resolve()
        if INBOX in candidate.parents and candidate.is_file():
            candidate.unlink()
    PENDING.unlink()
    print(f"{changed} link(s) atualizado(s) para o commit {ref[:7]}.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("baixar")
    rewrite = sub.add_parser("reescrever")
    rewrite.add_argument("--ref", required=True, help="SHA do commit que contém as imagens")
    args = parser.parse_args()
    return cmd_baixar() if args.cmd == "baixar" else cmd_reescrever(args.ref)


if __name__ == "__main__":
    sys.exit(main())
