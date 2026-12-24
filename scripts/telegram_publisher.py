#!/usr/bin/env python3
"""Publish one reserved Vitrine Certeira offer to the Telegram channel."""
from __future__ import annotations

import argparse
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATE_PATH = ROOT / "data" / "telegram-publisher-state.json"


def load_state() -> dict:
    if not STATE_PATH.exists():
        return {"publications": {}}
    return json.loads(STATE_PATH.read_text(encoding="utf-8"))


def save_state(state: dict) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    temp = STATE_PATH.with_suffix(".tmp")
    temp.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(STATE_PATH)


def publish(manifest_path: Path) -> int:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        raise RuntimeError("Configure TELEGRAM_BOT_TOKEN e TELEGRAM_CHAT_ID nos GitHub Secrets.")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    date = str(manifest.get("date") or "")
    slot = str(manifest.get("slot") or "")
    product_id = str(manifest.get("productId") or "")
    image_url = str(manifest.get("imageUrl") or "")
    caption = str(manifest.get("caption") or "").strip()
    product_page_url = str(manifest.get("dailyOfferPage") or "").strip()
    if not date or not slot or not product_id or not image_url.startswith("https://") or not caption or not product_page_url.startswith("https://"):
        raise ValueError("Manifesto incompleto para publicação no Telegram.")
    # Send subscribers to the Vitrine Certeira page that contains today's selected offers.
    caption = f"{caption}\n\n🔗 Veja esta oferta no nosso site:\n{product_page_url}"
    if len(caption) > 1024:
        raise ValueError("Legenda com link excede o limite de 1.024 caracteres do Telegram.")
    key = f"{date}:{slot}"
    state = load_state()
    publications = state.setdefault("publications", {})
    previous = publications.get(key, {})
    status = previous.get("status") if isinstance(previous, dict) else previous
    if status == "published":
        print(f"Telegram ({slot}): oferta já publicada; duplicação evitada.")
        return 0
    if status in {"sending", "review_required"}:
        print(f"Telegram ({slot}): tentativa anterior sem confirmação. Bloqueado para revisão manual.")
        return 0
    if previous and previous.get("productId") != product_id:
        raise RuntimeError("Produto do manifesto difere do produto já reservado para este horário.")
    duplicate_key = next(
        (existing_key for existing_key, item in publications.items()
         if existing_key != key and isinstance(item, dict)
         and item.get("productId") == product_id
         and item.get("status") in {"sending", "published", "review_required"}),
        None,
    )
    if duplicate_key:
        print(f"Telegram: produto {product_id} já consta no histórico ({duplicate_key}); envio bloqueado.")
        return 0

    publications[key] = {
        "status": "sending",
        "productId": product_id,
        "attemptedAt": datetime.now(timezone.utc).isoformat(),
    }
    save_state(state)

    try:
        endpoint = f"https://api.telegram.org/bot{token}/sendPhoto"
        data = urllib.parse.urlencode({
            "chat_id": chat_id,
            "photo": image_url,
            "caption": caption[:1024],
        }).encode("utf-8")
        request = urllib.request.Request(
            endpoint, data=data, method="POST",
            headers={"Content-Type": "application/x-www-form-urlencoded",
                     "User-Agent": "VitrineCerteiraTelegramPublisher/1.0"},
        )
        with urllib.request.urlopen(request, timeout=45) as response:
            payload = json.loads(response.read().decode("utf-8"))
        if not payload.get("ok") or not payload.get("result", {}).get("message_id"):
            raise RuntimeError(f"Telegram não confirmou a mensagem: {str(payload)[:800]}")
        message = payload["result"]
        publications[key] = {
            "status": "published",
            "productId": product_id,
            "messageId": message["message_id"],
            "chatId": str(message.get("chat", {}).get("id", chat_id)),
            "publishedAt": datetime.now(timezone.utc).isoformat(),
        }
        save_state(state)
        print(f"Telegram ({slot}): mensagem confirmada. message_id={message['message_id']}")
        return 0
    except Exception as exc:
        publications[key] = {
            "status": "review_required",
            "productId": product_id,
            "error": str(exc)[:1000],
            "attemptedAt": datetime.now(timezone.utc).isoformat(),
        }
        save_state(state)
        raise RuntimeError("Telegram não confirmou a publicação; estado bloqueado para evitar duplicação. " + str(exc)) from exc


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True, type=Path)
    args = parser.parse_args()
    return publish(args.manifest)


if __name__ == "__main__":
    raise SystemExit(main())
