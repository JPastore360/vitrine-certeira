#!/usr/bin/env python3
"""Prepare branded affiliate content and auto-schedule it through Metricool.

The workflow intentionally refuses stale or incomplete product data. Credentials
are read only from environment variables/GitHub Actions secrets; never commit tokens.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
FEED_PATH = ROOT / "data" / "shopee-products.json"
STATE_PATH = ROOT / "data" / "social-publisher-state.json"
ASSET_DIR = ROOT / "social-content" / "generated"
SITE_URL = "https://vitrinecerteira.com.br/"
RAW_BASE = "https://raw.githubusercontent.com/JPastore360/vitrine-certeira/main"
TIMEZONE = "America/Sao_Paulo"
MAX_FEED_AGE_HOURS = 36
REUSE_AFTER_DAYS = 21
METRICOOL_BASE = "https://app.metricool.com/api"

CATEGORY_HASHTAGS = {
    "tech": "#Tecnologia #Acessorios #Achados",
    "fitness": "#Fitness #TreinoEmCasa #Achados",
    "casa": "#Casa #Organizacao #Utilidades",
    "tools": "#Ferramentas #Utilidades #Achados",
    "auto": "#Automotivo #Carro #Achados",
    "agro": "#Agro #Jardinagem #Utilidades",
    "perfume": "#Perfumes #Beleza #Achados",
    "beauty": "#Skincare #CuidadosPessoais #Beleza",
    "games": "#Games #AcessoriosGamer #Tecnologia",
    "util": "#Utilidades #Achados #DicasDeCompra",
}

def log(message: str) -> None:
    print(f"[Vitrine Certeira] {message}", flush=True)


def safe_http_url(value: object) -> bool:
    try:
        parsed = urllib.parse.urlsplit(str(value or "").strip())
        return parsed.scheme == "https" and bool(parsed.hostname)
    except ValueError:
        return False


def parse_price(value: object) -> float | None:
    text = str(value or "").strip()
    match = re.search(r"R\$\s*([\d.]+,\d{2}|[\d,]+(?:\.\d{2})?)", text, re.I)
    if not match:
        return None
    number = match.group(1)
    if "," in number:
        number = number.replace(".", "").replace(",", ".")
    try:
        parsed = float(number)
        return parsed if math.isfinite(parsed) and parsed > 0 else None
    except ValueError:
        return None


def load_json(path: Path, default):
    if not path.exists():
        return default
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def validate_feed_timestamp(feed: dict, now: datetime | None = None) -> datetime:
    raw = str(feed.get("lastValidatedAt") or "").strip()
    if not raw:
        raise ValueError("O catálogo não informa lastValidatedAt; publicação bloqueada.")
    try:
        checked = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("lastValidatedAt inválido; publicação bloqueada.") from exc
    if checked.tzinfo is None:
        checked = checked.replace(tzinfo=timezone.utc)
    current = now or datetime.now(timezone.utc)
    age_hours = (current.astimezone(timezone.utc) - checked.astimezone(timezone.utc)).total_seconds() / 3600
    if age_hours < -1 or age_hours > MAX_FEED_AGE_HOURS:
        raise ValueError(
            f"Catálogo fora da janela de atualização ({age_hours:.1f} h; máximo {MAX_FEED_AGE_HOURS} h)."
        )
    return checked


def product_is_publishable(product: dict) -> bool:
    if not isinstance(product, dict):
        return False
    required = ("id", "name", "price", "image", "affiliateUrl", "category")
    if any(not str(product.get(field) or "").strip() for field in required):
        return False
    if not safe_http_url(product.get("image")) or not safe_http_url(product.get("affiliateUrl")):
        return False
    if parse_price(product.get("price")) is None:
        return False
    try:
        rating = float(product.get("ratingStar") or 0)
        sales = int(float(product.get("sales") or 0))
        commission = float(product.get("commissionRate") or 0)
    except (TypeError, ValueError):
        return False
    return rating >= 4.5 and sales >= 100 and commission > 0


def product_score(product: dict) -> float:
    sales = max(0, int(float(product.get("sales") or 0)))
    rating = min(5.0, max(0.0, float(product.get("ratingStar") or 0)))
    commission = min(1.0, max(0.0, float(product.get("commissionRate") or 0)))
    return math.log1p(sales) * rating * (1 + commission * 2)


def choose_product(feed: dict, state: dict, now: datetime | None = None) -> dict:
    validate_feed_timestamp(feed, now=now)
    products = feed.get("products")
    if not isinstance(products, list):
        raise ValueError("O feed não contém a lista products.")
    current_date = (now or datetime.now(ZoneInfo(TIMEZONE))).astimezone(ZoneInfo(TIMEZONE)).date()
    history = state.get("published", [])

    # If today's run already scheduled one channel, reuse that same product
    # so a retry can complete the other channel without publishing a second item.
    today_entry = next(
        (
            entry for entry in history
            if isinstance(entry, dict)
            and str(entry.get("date")) == current_date.isoformat()
        ),
        None,
    )
    if today_entry:
        already_selected = next(
            (
                product for product in products
                if str(product.get("id")) == str(today_entry.get("productId"))
                and product_is_publishable(product)
            ),
            None,
        )
        if already_selected:
            return already_selected

    blocked_ids = set()
    for entry in history:
        if not isinstance(entry, dict):
            continue
        try:
            published_date = datetime.fromisoformat(str(entry.get("date"))).date()
        except ValueError:
            continue
        if (current_date - published_date).days < REUSE_AFTER_DAYS:
            blocked_ids.add(str(entry.get("productId")))

    candidates = [
        product for product in products
        if product_is_publishable(product) and str(product.get("id")) not in blocked_ids
    ]
    if not candidates:
        raise ValueError("Nenhum produto passou pelos critérios de qualidade/recência ou todos foram usados recentemente.")
    return max(candidates, key=product_score)


def wrap_text(draw, text: str, font, max_width: int, max_lines: int = 3) -> list[str]:
    words = str(text).split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if draw.textbbox((0, 0), candidate, font=font)[2] <= max_width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        while lines[-1] and draw.textbbox((0, 0), lines[-1] + "…", font=font)[2] > max_width:
            lines[-1] = lines[-1][:-1]
        lines[-1] = lines[-1].rstrip() + "…"
    return lines


def render_creative(product: dict, destination: Path, width: int, height: int) -> None:
    try:
        from PIL import Image, ImageDraw, ImageFont, ImageOps
    except ImportError as exc:
        raise RuntimeError("Pillow não está instalado. Execute pip install Pillow.") from exc

    request = urllib.request.Request(
        str(product["image"]),
        headers={"User-Agent": "VitrineCerteiraSocialPublisher/1.0"},
    )
    with urllib.request.urlopen(request, timeout=25) as response:
        content_type = response.headers.get("Content-Type", "")
        raw = response.read(8 * 1024 * 1024 + 1)
    if len(raw) > 8 * 1024 * 1024:
        raise ValueError("Imagem excede o limite de 8 MB.")
    if content_type and not content_type.lower().startswith("image/"):
        raise ValueError("A URL do produto não retornou uma imagem.")
    import io
    source = Image.open(io.BytesIO(raw)).convert("RGB")
    if source.width < 240 or source.height < 240:
        raise ValueError("Imagem do produto tem resolução insuficiente.")

    canvas = Image.new("RGB", (width, height), "#101012")
    draw = ImageDraw.Draw(canvas)
    font_dir = Path("/usr/share/fonts/truetype/dejavu")
    regular = font_dir / "DejaVuSans.ttf"
    bold = font_dir / "DejaVuSans-Bold.ttf"

    def font(size: int, heavy: bool = False):
        try:
            return ImageFont.truetype(str(bold if heavy else regular), size)
        except OSError:
            return ImageFont.load_default()

    margin = int(width * 0.075)
    draw.rounded_rectangle(
        (margin, int(height * 0.045), width - margin, int(height * 0.125)),
        radius=24, fill="#ff922e"
    )
    brand_font = font(int(width * 0.033), True)
    draw.text((margin + 26, int(height * 0.064)), "VITRINE CERTEIRA  •  ACHADO DO DIA", font=brand_font, fill="#171717")

    image_top = int(height * 0.17)
    image_bottom = int(height * 0.65)
    image_box = (margin, image_top, width - margin, image_bottom)
    draw.rounded_rectangle(image_box, radius=30, fill="#ffffff")
    fitted = ImageOps.contain(source, (width - 2 * margin - 36, image_bottom - image_top - 36))
    canvas.paste(fitted, ((width - fitted.width) // 2, image_top + (image_bottom - image_top - fitted.height) // 2))

    title_font = font(int(width * 0.046), True)
    y = int(height * 0.69)
    for line in wrap_text(draw, product["name"], title_font, width - 2 * margin, max_lines=3):
        draw.text((margin, y), line, font=title_font, fill="#f7f7f7")
        y += int(width * 0.06)

    price_font = font(int(width * 0.06), True)
    draw.text((margin, int(height * 0.84)), str(product["price"]), font=price_font, fill="#ffad52")
    small = font(int(width * 0.023))
    draw.text((margin, int(height * 0.91)), "Confira preço e disponibilidade no site.", font=small, fill="#dedee2")
    draw.text((margin, int(height * 0.945)), "VITRINECERTEIRA.COM.BR  |  LINK AFILIADO", font=small, fill="#a7a7ad")

    destination.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(destination, "JPEG", quality=90, optimize=True)


def build_caption(product: dict) -> str:
    category = str(product.get("categoryName") or "Achados")
    hashtags = CATEGORY_HASHTAGS.get(str(product.get("category") or ""), "#Achados #ComprasInteligentes")
    rating = float(product.get("ratingStar") or 0)
    sales = int(float(product.get("sales") or 0))
    lines = [
        "🔎 ACHADO SELECIONADO PELA VITRINE CERTEIRA",
        "",
        str(product["name"]),
        f"💰 Preço consultado no catálogo: {product['price']}",
        f"⭐ Avaliação informada: {rating:.1f}/5",
        f"🛍️ Categoria: {category}",
        "",
        "Confira os detalhes, disponibilidade e preço final na loja parceira.",
        "Acesse: https://vitrinecerteira.com.br/",
        "",
        "Aviso de afiliado: esta publicação contém divulgação por link de afiliado. Podemos receber comissão por compras qualificadas, sem custo adicional para você.",
        "",
        f"{hashtags} #VitrineCerteira",
    ]
    return "\n".join(lines)


def metricool_request(method: str, path: str, token: str, user_id: str, blog_id: str, payload=None):
    query = urllib.parse.urlencode({"userId": user_id, "blogId": blog_id})
    url = f"{METRICOOL_BASE}{path}?{query}"
    data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={
            "X-Mc-Auth": token,
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "VitrineCerteiraSocialPublisher/1.0",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=40) as response:
            content = response.read().decode("utf-8")
            return json.loads(content) if content.strip() else {}
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:1000]
        raise RuntimeError(f"Metricool respondeu HTTP {exc.code}: {body}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Falha de conexão com Metricool: {exc.reason}") from exc


def extract_normalized_url(value) -> str:
    if isinstance(value, str) and value.startswith("https://"):
        return value
    if isinstance(value, dict):
        for key in ("url", "normalizedUrl", "mediaUrl", "fileUrl"):
            candidate = value.get(key)
            if isinstance(candidate, str) and candidate.startswith("https://"):
                return candidate
        for key in ("data", "result", "media", "file"):
            if key in value:
                found = extract_normalized_url(value[key])
                if found:
                    return found
    if isinstance(value, list):
        for item in value:
            found = extract_normalized_url(item)
            if found:
                return found
    return ""


def normalize_media(image_url: str, token: str, user_id: str, blog_id: str) -> str:
    query = urllib.parse.urlencode({
        "userId": user_id,
        "blogId": blog_id,
        "url": image_url,
        "detailedErrors": "true",
    })
    request = urllib.request.Request(
        f"{METRICOOL_BASE}/actions/normalize/image/url?{query}",
        headers={"X-Mc-Auth": token, "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            result = json.loads(response.read().decode("utf-8"))
    except (urllib.error.HTTPError, urllib.error.URLError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Metricool não conseguiu preparar a imagem: {exc}") from exc
    normalized = extract_normalized_url(result)
    if not normalized:
        raise RuntimeError("Metricool não retornou uma URL de mídia normalizada; publicação bloqueada.")
    return normalized


def load_state() -> dict:
    return load_json(STATE_PATH, {"published": [], "lastRun": None})


def save_state(state: dict) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def prepare(manifest_path: Path) -> None:
    feed = load_json(FEED_PATH, {})
    state = load_state()
    now = datetime.now(ZoneInfo(TIMEZONE))
    product = choose_product(feed, state, now=now)
    product_id = re.sub(r"[^a-zA-Z0-9_-]", "-", str(product["id"]))
    date_key = now.date().isoformat()
    image_path = ASSET_DIR / f"{date_key}-{product_id}.jpg"
    render_creative(product, image_path, 1080, 1350)
    image_url = f"{RAW_BASE}/social-content/generated/{image_path.name}"
    manifest = {
        "date": date_key,
        "createdAt": now.isoformat(),
        "publishAt": (now + timedelta(minutes=20)).replace(second=0, microsecond=0).isoformat(),
        "productId": str(product["id"]),
        "product": product,
        "caption": build_caption(product),
        "imagePath": str(image_path.relative_to(ROOT)),
        "imageUrl": image_url,
        "siteUrl": SITE_URL,
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    log(f"Conteúdo preparado para {product['name']}.")
    log(f"Imagem gerada: {image_path.relative_to(ROOT)}")
    log(f"Manifesto: {manifest_path}")


def publish(manifest_path: Path) -> int:
    token = os.environ.get("METRICOOL_API_TOKEN", "").strip()
    user_id = os.environ.get("METRICOOL_USER_ID", "").strip()
    blog_id = os.environ.get("METRICOOL_BLOG_ID", "").strip()
    board_id = os.environ.get("METRICOOL_PINTEREST_BOARD_ID", "").strip()
    if not token or not user_id or not blog_id:
        log("PUBLICAÇÃO NÃO EXECUTADA: configure METRICOOL_API_TOKEN, METRICOOL_USER_ID e METRICOOL_BLOG_ID nos GitHub Secrets.")
        return 0

    manifest = load_json(manifest_path, {})
    if not manifest.get("productId") or not safe_http_url(manifest.get("imageUrl")):
        raise ValueError("Manifesto incompleto ou mídia inválida.")
    if not str(manifest.get("caption") or "").strip() or "Aviso de afiliado" not in manifest["caption"]:
        raise ValueError("Aviso de afiliado ausente; publicação bloqueada.")

    state = load_state()
    entry = next((item for item in state.get("published", []) if item.get("date") == manifest["date"] and item.get("productId") == manifest["productId"]), None)
    if entry is None:
        entry = {"date": manifest["date"], "productId": manifest["productId"], "channels": {}}
        state.setdefault("published", []).append(entry)

    errors = []
    image_cache = None
    scheduled_at = datetime.fromisoformat(manifest["publishAt"]).astimezone(ZoneInfo(TIMEZONE))
    date_time = scheduled_at.strftime("%Y-%m-%dT%H:%M:%S")
    product = manifest["product"]
    short_title = str(product.get("name") or "Achado selecionado")[:95]

    channels = [
        ("instagram", "instagram", {"type": "POST"}),
        ("pinterest", "pinterest", {"boardId": board_id, "pinTitle": short_title, "pinLink": SITE_URL}),
    ]
    for channel, provider, network_data in channels:
        if channel in entry["channels"]:
            log(f"{channel}: já existe agendamento registrado para este produto/data; ignorando duplicata.")
            continue
        if channel == "pinterest" and not board_id:
            log("Pinterest não agendado: configure METRICOOL_PINTEREST_BOARD_ID com o ID do quadro.")
            continue
        try:
            if image_cache is None:
                image_cache = normalize_media(manifest["imageUrl"], token, user_id, blog_id)
            payload = {
                "publicationDate": {"dateTime": date_time, "timezone": TIMEZONE},
                "text": manifest["caption"],
                "providers": [{"network": provider}],
                "media": [image_cache],
                "autoPublish": True,
            }
            if channel == "instagram":
                payload["instagramData"] = network_data
            else:
                payload["pinterestData"] = network_data
            job_id = f"vc-{manifest['date']}-{manifest['productId']}-{channel}"
            query = urllib.parse.urlencode({"userId": user_id, "blogId": blog_id, "jobId": job_id})
            # The scheduler endpoint accepts jobId as an optional query parameter.
            request = urllib.request.Request(
                f"{METRICOOL_BASE}/v2/scheduler/posts?{query}",
                data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                method="POST",
                headers={
                    "X-Mc-Auth": token,
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "User-Agent": "VitrineCerteiraSocialPublisher/1.0",
                },
            )
            try:
                with urllib.request.urlopen(request, timeout=45) as response:
                    result = json.loads(response.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                body = exc.read().decode("utf-8", errors="replace")[:1000]
                raise RuntimeError(f"Metricool HTTP {exc.code}: {body}") from exc
            data = result.get("data", {}) if isinstance(result, dict) else {}
            entry["channels"][channel] = {
                "status": "scheduled",
                "postId": data.get("id") if isinstance(data, dict) else None,
                "scheduledAt": manifest["publishAt"],
            }
            save_state(state)
            log(f"{channel}: agendamento criado com autoPublish=true.")
        except Exception as exc:
            errors.append(f"{channel}: {exc}")
            log(f"ERRO {channel}: {exc}")

    state["lastRun"] = datetime.now(timezone.utc).isoformat()
    save_state(state)
    if errors:
        raise RuntimeError("Falha em um ou mais canais: " + " | ".join(errors))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("prepare", "publish"))
    parser.add_argument("--manifest", required=True, type=Path)
    args = parser.parse_args()
    try:
        if args.command == "prepare":
            prepare(args.manifest)
            return 0
        return publish(args.manifest)
    except Exception as exc:
        log(f"ERRO: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
