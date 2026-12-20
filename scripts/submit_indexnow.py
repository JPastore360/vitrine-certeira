#!/usr/bin/env python3
"""Prepare and submit only changed public HTML URLs to IndexNow.

The API key is public by protocol design. Its matching text file is published
at the site root and is used by IndexNow engines to verify domain control.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
BASE_URL = "https://vitrinecerteira.com.br"
ENDPOINT = "https://api.indexnow.org/indexnow"
MAX_URLS = 10_000


def read_key() -> str:
    candidates = [
        path for path in ROOT.glob("*.txt")
        if re.fullmatch(r"[A-Za-z0-9-]{8,128}", path.stem)
    ]
    if len(candidates) != 1:
        raise ValueError(
            "Esperado exatamente um arquivo público de chave IndexNow "
            "no formato <chave>.txt na raiz do projeto."
        )
    key = candidates[0].stem
    content = candidates[0].read_text(encoding="utf-8").strip()
    if content != key:
        raise ValueError("O conteúdo do arquivo público deve ser igual ao nome da chave.")
    return key


def public_url_for_path(path: str) -> str | None:
    path = path.replace("\\", "/").lstrip("./")
    if not path.lower().endswith((".html", ".htm")):
        return None
    if path == "index.html":
        suffix = "/"
    elif path.endswith("/index.html"):
        suffix = "/" + path[: -len("index.html")]
    else:
        suffix = "/" + quote(path, safe="/-._~")
    return BASE_URL + suffix


def changed_html_urls() -> list[str]:
    result = subprocess.run(
        ["git", "status", "--porcelain", "--untracked-files=all"],
        cwd=ROOT, check=True, capture_output=True, text=True,
    )
    urls: set[str] = set()
    for line in result.stdout.splitlines():
        if len(line) < 4:
            continue
        raw_path = line[3:].strip()
        # Git may quote unusual filenames; generated site paths are ordinary UTF-8.
        if " -> " in raw_path:
            raw_path = raw_path.split(" -> ", 1)[1]
        raw_path = raw_path.strip('"')
        url = public_url_for_path(raw_path)
        if url:
            urls.add(url)
    return sorted(urls)


def prepare(output: Path) -> int:
    urls = changed_html_urls()
    if len(urls) > MAX_URLS:
        raise ValueError(f"{len(urls)} URLs excedem o limite de {MAX_URLS} por envio.")
    output.write_text(json.dumps(urls, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"IndexNow: {len(urls)} URL(s) HTML alterada(s) preparada(s).")
    return len(urls)


def wait_for_public_key(key: str, attempts: int = 30, delay: int = 10) -> None:
    key_url = f"{BASE_URL}/{key}.txt"
    for attempt in range(1, attempts + 1):
        try:
            request = Request(key_url, headers={"User-Agent": "VitrineCerteira-IndexNow/1.0"})
            with urlopen(request, timeout=15) as response:
                body = response.read(512).decode("utf-8", errors="replace").strip()
                if response.status == 200 and body == key:
                    print("IndexNow: arquivo público da chave confirmado.")
                    return
        except (HTTPError, URLError, TimeoutError, OSError):
            pass
        print(f"Aguardando publicação do arquivo da chave ({attempt}/{attempts})...")
        if attempt < attempts:
            time.sleep(delay)
    raise RuntimeError("O arquivo público da chave ainda não está disponível; envio cancelado.")


def submit(payload: Path) -> None:
    key = read_key()
    urls = json.loads(payload.read_text(encoding="utf-8"))
    if not isinstance(urls, list) or not all(
        isinstance(url, str) and url.startswith(BASE_URL + "/") for url in urls
    ):
        raise ValueError("Payload inválido: todas as URLs devem pertencer ao domínio canônico.")
    if not urls:
        print("IndexNow: nenhuma página HTML alterada; nada a enviar.")
        return
    if len(urls) > MAX_URLS:
        raise ValueError(f"Payload excede {MAX_URLS} URLs.")

    wait_for_public_key(key)
    body = json.dumps({
        "host": "vitrinecerteira.com.br",
        "key": key,
        "keyLocation": f"{BASE_URL}/{key}.txt",
        "urlList": urls,
    }).encode("utf-8")
    request = Request(
        ENDPOINT, data=body, method="POST",
        headers={"Content-Type": "application/json; charset=utf-8"},
    )
    try:
        with urlopen(request, timeout=30) as response:
            status = response.status
    except HTTPError as error:
        status = error.code
        detail = error.read(1000).decode("utf-8", errors="replace")
        raise RuntimeError(f"IndexNow respondeu HTTP {status}: {detail}") from error
    if status not in (200, 202):
        raise RuntimeError(f"IndexNow respondeu HTTP inesperado: {status}")
    print(f"IndexNow aceitou {len(urls)} URL(s), HTTP {status}.")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepare", type=Path, help="Grava URLs HTML alteradas em JSON.")
    parser.add_argument("--submit", type=Path, help="Envia o JSON preparado ao IndexNow.")
    args = parser.parse_args()
    if bool(args.prepare) == bool(args.submit):
        parser.error("Informe exatamente uma opção: --prepare ou --submit.")
    if args.prepare:
        prepare(args.prepare)
    else:
        submit(args.submit)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERRO IndexNow: {exc}", file=sys.stderr)
        raise SystemExit(1)
