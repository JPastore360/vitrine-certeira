#!/usr/bin/env python3
"""Prepare and publish daily affiliate content for Vitrine Certeira.

Instagram publishing uses Meta's Instagram API with Unified Login
(Business Integration System User access token). Pinterest publishing uses
the business account's native RSS auto-publish feature; no Pinterest API
token or paid scheduler is required.
"""
from __future__ import annotations

import argparse
import html
import json
import math
import os
import re
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path
from zoneinfo import ZoneInfo

try:
    from .analytics_tracking import analytics_tracking_script
    from .product_taxonomy import classify_product_category
except ImportError:  # Support direct execution as `python scripts/social_publisher.py`.
    from analytics_tracking import analytics_tracking_script
    from product_taxonomy import classify_product_category

ROOT = Path(__file__).resolve().parents[1]
FEED_PATH = ROOT / "data" / "shopee-products.json"
STATE_PATH = ROOT / "data" / "social-publisher-state.json"
PINTEREST_STATE_PATH = ROOT / "data" / "pinterest-rss-state.json"
PINTEREST_RSS_PATH = ROOT / "pinterest-rss.xml"
DAILY_OFFER_PAGE = ROOT / "vitrine" / "index.html"
ASSET_DIR = ROOT / "social-content" / "generated"
SITE_BASE = "https://vitrinecerteira.com.br"
SITE_URL = SITE_BASE + "/"
TIMEZONE = "America/Sao_Paulo"
MAX_FEED_AGE_HOURS = 36
SLOT_ORDER = ("morning", "afternoon", "evening")
SLOT_LABELS = {"morning": "Manhã", "afternoon": "Tarde", "evening": "Noite"}
REUSE_AFTER_DAYS = 21
# Pinterest RSS is intentionally paused while the domain-level spam block is reviewed.
# Do not add, refresh, or republish affiliate Pins until a compliant relaunch is approved.
PINTEREST_RSS_PUBLISHING_ENABLED = False
PINTEREST_DAILY_PIN_LIMIT = 40
PINTEREST_INITIAL_DAILY_PIN_LIMIT = 40
PINTEREST_ALLOWED_DAILY_PIN_LIMITS = (40, 80, 120, 200)
PINTEREST_RSS_ITEMS = 1000  # histórico suficiente para a fila RSS do Pinterest
META_GRAPH_VERSION = "v27.0"
META_GRAPH_BASE = f"https://graph.facebook.com/{META_GRAPH_VERSION}"
EXPECTED_INSTAGRAM_USERNAME = "juliopastoreoficial"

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

CATEGORY_LANDING_PAGES = {
    "tech": "tecnologia.html",
    "fitness": "categorias.html",
    "casa": "casa-utilidades.html",
    "tools": "ferramentas.html",
    "auto": "automotivo.html",
    "agro": "agro.html",
    "perfume": "perfumes.html",
    "beauty": "categorias.html",
    "games": "games.html",
    "util": "casa-utilidades.html",
}

CATEGORY_DISPLAY_NAMES = {
    "tech": "Tecnologia",
    "fitness": "Academia & Fitness",
    "casa": "Casa & Cozinha",
    "tools": "Ferramentas",
    "auto": "Automotivo",
    "agro": "Agro & Campo",
    "perfume": "Perfumes",
    "beauty": "Beleza & Skincare",
    "games": "Games & Acessórios",
    "util": "Utilidades",
}



def log(message: str) -> None:
    print(f"[Vitrine Certeira] {message}", flush=True)


def normalize_product_category(product: dict) -> dict:
    """Apply the shared product-first taxonomy to every social-facing surface."""
    normalized = dict(product)
    category = classify_product_category(
        normalized.get("name", ""),
        normalized.get("category", "util"),
    )
    normalized["category"] = category
    normalized["categoryName"] = CATEGORY_DISPLAY_NAMES.get(category, "Utilidades")
    return normalized


def is_site_landing_url(value: object) -> bool:
    """Reject Pinterest RSS destinations outside the claimed Vitrine Certeira domain."""
    try:
        parsed = urllib.parse.urlsplit(str(value or "").strip())
        return (
            parsed.scheme.lower() == "https"
            and (parsed.hostname or "").lower() == "vitrinecerteira.com.br"
            and parsed.username is None
            and parsed.password is None
            and not parsed.query
            and not parsed.fragment
        )
    except ValueError:
        return False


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


def save_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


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


def resolve_slot(now: datetime | None = None, requested_slot: str = "auto") -> str:
    """Resolve a publication slot in America/Sao_Paulo."""
    if requested_slot not in {"auto", *SLOT_ORDER}:
        raise ValueError(f"Horário inválido: {requested_slot}.")
    if requested_slot != "auto":
        return requested_slot
    local_now = (now or datetime.now(ZoneInfo(TIMEZONE))).astimezone(ZoneInfo(TIMEZONE))
    if local_now.hour < 13:
        return "morning"
    if local_now.hour < 18:
        return "afternoon"
    return "evening"


def normalize_state_slots(state: dict) -> dict:
    """Migrate legacy once-daily entries to morning/afternoon/evening slots."""
    for entry in state.get("published", []):
        if not isinstance(entry, dict) or entry.get("slot") in SLOT_ORDER:
            continue
        timestamp = None
        channels = entry.get("channels", {})
        instagram = channels.get("instagram", {}) if isinstance(channels, dict) else {}
        if isinstance(instagram, dict):
            timestamp = instagram.get("publishedAt") or instagram.get("attemptedAt")
        if not timestamp:
            timestamp = entry.get("preparedAt") or entry.get("createdAt")
        if timestamp:
            try:
                parsed = datetime.fromisoformat(str(timestamp).replace("Z", "+00:00"))
                if parsed.tzinfo is None:
                    parsed = parsed.replace(tzinfo=timezone.utc)
                local_hour = parsed.astimezone(ZoneInfo(TIMEZONE)).hour
                entry["slot"] = "morning" if local_hour < 13 else "afternoon" if local_hour < 18 else "evening"
                continue
            except ValueError:
                pass
        entry["slot"] = "morning"
    return state


def choose_product(
    feed: dict,
    state: dict,
    now: datetime | None = None,
    slot: str = "auto",
) -> dict:
    validate_feed_timestamp(feed, now=now)
    products = feed.get("products")
    if not isinstance(products, list):
        raise ValueError("O feed não contém a lista products.")
    products = [
        normalize_product_category(product)
        for product in products
        if isinstance(product, dict)
    ]
    current = (now or datetime.now(ZoneInfo(TIMEZONE))).astimezone(ZoneInfo(TIMEZONE))
    current_date = current.date()
    selected_slot = resolve_slot(current, slot)
    state = normalize_state_slots(state)
    history = state.get("published", [])

    # Retries of the same daily slot always resume the same product.
    slot_entry = next(
        (
            entry for entry in history
            if isinstance(entry, dict)
            and str(entry.get("date")) == current_date.isoformat()
            and entry.get("slot") == selected_slot
        ),
        None,
    )
    if slot_entry:
        selected = next(
            (
                product for product in products
                if str(product.get("id")) == str(slot_entry.get("productId"))
                and product_is_publishable(product)
            ),
            None,
        )
        if selected:
            return selected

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
        raise ValueError(
            "Nenhum produto passou pelos critérios de qualidade/recência ou todos foram usados recentemente."
        )

    # Balance categories over the recent publication history instead of always
    # selecting the single highest-scoring item (which can overrepresent beauty).
    product_by_id = {str(product.get("id")): product for product in products}
    recent_category_counts: dict[str, int] = {}
    for entry in history:
        try:
            published_date = datetime.fromisoformat(str(entry.get("date"))).date()
        except (TypeError, ValueError):
            continue
        if (current_date - published_date).days > 7:
            continue
        prior_product = product_by_id.get(str(entry.get("productId")))
        if prior_product:
            category = str(prior_product.get("category") or "other")
            recent_category_counts[category] = recent_category_counts.get(category, 0) + 1

    available_categories = {str(product.get("category") or "other") for product in candidates}
    least_used_count = min(recent_category_counts.get(category, 0) for category in available_categories)
    least_used_categories = {
        category for category in available_categories
        if recent_category_counts.get(category, 0) == least_used_count
    }
    diversified = [
        product for product in candidates
        if str(product.get("category") or "other") in least_used_categories
    ]
    return max(diversified, key=product_score)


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


def render_creative(product: dict, destination: Path, width: int = 1080, height: int = 1350, story_mode: bool = False) -> None:
    try:
        from PIL import Image, ImageDraw, ImageFont, ImageOps
    except ImportError as exc:
        raise RuntimeError("Pillow não está instalado. Execute pip install Pillow.") from exc

    request = urllib.request.Request(
        str(product["image"]),
        headers={"User-Agent": "VitrineCerteiraSocialPublisher/1.0"},
    )
    try:
        with urllib.request.urlopen(request, timeout=25) as response:
            content_type = response.headers.get("Content-Type", "")
            raw = response.read(8 * 1024 * 1024 + 1)
    except (urllib.error.URLError, urllib.error.HTTPError) as exc:
        raise RuntimeError(f"Não foi possível baixar a imagem do produto: {exc}") from exc
    if len(raw) > 8 * 1024 * 1024:
        raise ValueError("Imagem excede o limite de 8 MB.")
    if content_type and not content_type.lower().startswith("image/"):
        raise ValueError("A URL do produto não retornou uma imagem.")

    import io
    try:
        source = Image.open(io.BytesIO(raw)).convert("RGB")
    except Exception as exc:
        raise ValueError("O arquivo de imagem do produto é inválido.") from exc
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
    cta_text = "ACESSE O LINK DA BIO  ↑"
    cta_font = font(int(width * 0.029), True)
    cta_top = int(height * 0.895)
    cta_bottom = int(height * 0.945)
    draw.rounded_rectangle(
        (margin, cta_top, width - margin, cta_bottom),
        radius=22, fill="#ff922e"
    )
    cta_box = draw.textbbox((0, 0), cta_text, font=cta_font)
    cta_width = cta_box[2] - cta_box[0]
    cta_height = cta_box[3] - cta_box[1]
    draw.text(
        ((width - cta_width) // 2, cta_top + (cta_bottom - cta_top - cta_height) // 2 - cta_box[1]),
        cta_text, font=cta_font, fill="#171717"
    )
    small = font(int(width * 0.020))
    footer = "VITRINECERTEIRA.COM.BR  |  OFERTAS NO PERFIL"
    draw.text((margin, int(height * 0.958)), footer, font=small, fill="#a7a7ad")

    destination.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(destination, "JPEG", quality=90, optimize=True)


def build_caption(product: dict) -> str:
    category = str(product.get("categoryName") or "Achados")
    hashtags = CATEGORY_HASHTAGS.get(str(product.get("category") or ""), "#Achados #ComprasInteligentes")
    rating = float(product.get("ratingStar") or 0)
    lines = [
        "🔎 ACHADO SELECIONADO PELA VITRINE CERTEIRA",
        "",
        str(product["name"]),
        f"💰 Preço consultado no catálogo: {product['price']}",
        f"⭐ Avaliação informada: {rating:.1f}/5",
        f"🛍️ Categoria: {category}",
        "",
        "👇 Quer comprar este produto? Toque no nosso perfil e acesse o LINK DA BIO.",
        "A oferta e o botão de compra estão na Vitrine Certeira: https://vitrinecerteira.com.br/vitrine/",
        "",
        "Aviso de afiliado: esta publicação contém divulgação por link de afiliado. Podemos receber comissão por compras qualificadas, sem custo adicional para você.",
        "",
        f"{hashtags} #VitrineCerteira",
    ]
    caption = "\n".join(lines)
    if len(caption) > 2200:
        raise ValueError("Legenda excede o limite de 2.200 caracteres.")
    return caption


def build_daily_offer_page(products: list[dict] | dict, destination: Path = DAILY_OFFER_PAGE) -> None:
    """Render the stable /vitrine/ page with every selected offer for today."""
    if isinstance(products, dict):
        products = [products]
    if not isinstance(products, list):
        raise ValueError("A página da Vitrine precisa receber uma lista de produtos.")
    valid_products = []
    seen_ids = set()
    for product in products:
        if not isinstance(product, dict) or not product_is_publishable(product):
            continue
        product = normalize_product_category(product)
        product_id = str(product.get("id"))
        if product_id in seen_ids:
            continue
        seen_ids.add(product_id)
        valid_products.append(product)
    if not valid_products:
        raise ValueError("Nenhuma oferta válida para gerar a página da Vitrine.")

    slot_rank = {slot: index for index, slot in enumerate(SLOT_ORDER)}
    valid_products.sort(key=lambda item: slot_rank.get(item.get("slot"), 99))
    primary = valid_products[0]
    primary_title = str(primary.get("name") or "Ofertas selecionadas")
    description_text = (
        f"{len(valid_products)} ofertas selecionadas pela Vitrine Certeira. "
        "Confira preços, detalhes e disponibilidade nas lojas parceiras."
    )
    title = html.escape("Vitrine Certeira | Ofertas selecionadas")
    description = html.escape(description_text, quote=True)
    canonical = f"{SITE_BASE}/vitrine/"
    page_cards = []

    for index, product in enumerate(valid_products, start=1):
        product_title = html.escape(str(product.get("name") or "Produto selecionado"))
        product_alt = html.escape(str(product.get("name") or "Produto selecionado"), quote=True)
        price = html.escape(str(product.get("price") or "Consulte o preço"))
        category = html.escape(str(product.get("categoryName") or "Achados"))
        image_url = html.escape(str(product.get("image") or ""), quote=True)
        affiliate_url = html.escape(str(product.get("affiliateUrl") or ""), quote=True)
        store = str(product.get("store") or "").strip()
        store_name = html.escape(store if store else "loja parceira")
        rating = float(product.get("ratingStar") or 0)
        sales = int(float(product.get("sales") or 0))
        slot = str(product.get("slot") or "")
        slot_label = SLOT_LABELS.get(slot, "Oferta selecionada")
        if not safe_http_url(product.get("image")) or not safe_http_url(product.get("affiliateUrl")):
            raise ValueError(f"Oferta {product.get('id')} sem imagem ou link afiliado HTTPS.")
        page_cards.append(f"""
      <article class="offer-card" data-vc-product-id="{html.escape(str(product.get('itemId') or product.get('id') or ''), quote=True)}" data-vc-product-name="{product_title}" data-vc-product-category="{html.escape(str(product.get('category') or ''), quote=True)}" data-vc-product-sales="{sales}" data-vc-product-rating="{rating:.1f}">
        <div class="offer-topline"><span>OFERTA {index:02d}</span><span>{html.escape(slot_label.upper())}</span></div>
        <h2>{product_title}</h2>
        <img class="product-image" src="{image_url}" alt="{product_alt}" loading="lazy">
        <div class="info">
          <span class="pill">{category}</span>
          <span class="pill">⭐ {rating:.1f}/5</span>
          <span class="pill">{sales:,} vendas informadas</span>
        </div>
        <p class="price">{price}</p>
        <p class="note">Preço e disponibilidade podem mudar na loja parceira. Confira as condições antes de concluir a compra.</p>
        <a class="cta" href="{affiliate_url}" target="_blank" rel="sponsored nofollow noopener">VER OFERTA NA {store_name.upper()} →</a>
      </article>""")

    cards_html = "\n".join(page_cards)
    page = f"""<!doctype html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title}</title>
  <meta name="description" content="{description}">
  <link rel="canonical" href="{canonical}">
  <meta property="og:type" content="website">
  <meta property="og:title" content="{title}">
  <meta property="og:description" content="{description}">
  <meta property="og:image" content="{html.escape(str(primary.get('image') or ''), quote=True)}">
  <meta property="og:url" content="{canonical}">
  <meta name="theme-color" content="#111111">
  {analytics_tracking_script("social_landing")}
  <style>
    :root {{ color-scheme: dark; font-family: Inter, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; min-height: 100vh; background: #101012; color: #f7f7f7; }}
    main {{ width: min(100% - 32px, 1080px); margin: 0 auto; padding: 28px 0 48px; }}
    .brand {{ display: inline-flex; align-items: center; gap: 10px; padding: 13px 18px; border-radius: 15px; background: #ff922e; color: #171717; font-weight: 900; letter-spacing: .04em; }}
    .intro {{ margin: 28px 0 24px; }}
    .eyebrow {{ margin: 0 0 8px; color: #ffad52; font-size: .82rem; font-weight: 800; letter-spacing: .08em; text-transform: uppercase; }}
    h1 {{ margin: 0 0 10px; font-size: clamp(1.8rem, 5vw, 2.7rem); line-height: 1.12; }}
    .intro-note {{ margin: 0; color: #bdbdc4; line-height: 1.55; }}
    .offers {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 310px), 1fr)); gap: 20px; align-items: start; }}
    .offer-card {{ min-width: 0; padding: 18px; border: 1px solid #34343a; border-radius: 20px; background: #17171b; }}
    .offer-topline {{ display: flex; flex-wrap: wrap; justify-content: space-between; gap: 8px; color: #ffad52; font-size: .72rem; font-weight: 900; letter-spacing: .08em; }}
    h2 {{ margin: 12px 0 14px; font-size: clamp(1.1rem, 3vw, 1.35rem); line-height: 1.28; }}
    .product-image {{ display: block; width: 100%; height: 260px; object-fit: contain; border-radius: 15px; background: #fff; }}
    .info {{ display: flex; flex-wrap: wrap; gap: 7px; margin: 15px 0; }}
    .pill {{ border: 1px solid #34343a; border-radius: 999px; padding: 7px 10px; color: #d7d7dc; font-size: .78rem; }}
    .price {{ margin: 14px 0 6px; color: #ffad52; font-size: clamp(1.65rem, 5vw, 2.2rem); font-weight: 900; }}
    .note {{ margin: 0 0 16px; color: #bdbdc4; line-height: 1.5; font-size: .9rem; }}
    .cta {{ display: flex; justify-content: center; align-items: center; width: 100%; min-height: 56px; padding: 14px 16px; border-radius: 13px; background: #ff922e; color: #171717; text-decoration: none; font-size: 1rem; font-weight: 900; text-align: center; }}
    .disclosure {{ margin-top: 24px; border: 1px solid #34343a; border-radius: 14px; padding: 14px 16px; color: #bdbdc4; font-size: .88rem; line-height: 1.55; }}
    footer {{ margin-top: 24px; color: #8e8e96; font-size: .82rem; text-align: center; }}
    footer a {{ color: #ffad52; }}
    @media (max-width: 540px) {{ main {{ width: min(100% - 24px, 680px); padding-top: 18px; }} .offers {{ grid-template-columns: 1fr; }} .offer-card {{ padding: 15px; }} .product-image {{ height: 245px; }} }}
  </style>
</head>
<body>
  <main>
    <div class="brand">VITRINE CERTEIRA <span>•</span> SELEÇÃO DA VITRINE</div>
    <section class="intro">
      <p class="eyebrow">Curadoria diária de produtos</p>
      <h1>Ofertas selecionadas para boas escolhas.</h1>
      <p class="intro-note">Confira as opções de hoje, compare os detalhes e acesse cada loja parceira diretamente pelo botão da oferta.</p>
    </section>
    <section class="offers" aria-label="Ofertas selecionadas">
      {cards_html}
    </section>
    <div class="disclosure">
      <strong>Transparência:</strong> esta página contém links de afiliados. A Vitrine Certeira pode receber comissão por compras qualificadas, sem custo adicional para você.
    </div>
    <footer>
      <p>Seleção atualizada diariamente pela Vitrine Certeira.</p>
      <a href="{SITE_URL}">Conheça o site completo</a>
    </footer>
  </main>
</body>
</html>
"""
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(page, encoding="utf-8")


def pinterest_product_slug(product: dict) -> str:
    name = unicodedata.normalize("NFKD", str(product.get("name") or ""))
    name = name.encode("ascii", "ignore").decode()
    name = re.sub(r"[^a-zA-Z0-9]+", "-", name.lower()).strip("-")
    name = name[:72].strip("-") or "produto"
    product_id = re.sub(r"[^a-zA-Z0-9]+", "-", str(product.get("itemId") or product.get("id") or ""))
    product_id = product_id[-18:].strip("-") or "item"
    return f"{name}-{product_id}"


def pinterest_landing_url(product: dict) -> str:
    # Pinterest's outbound-link scanner can misclassify tracking-query URLs.
    # Use the clean canonical product URL; attribution remains available through
    # on-site affiliate-click tracking after visitors reach the product page.
    return f"{SITE_BASE}/produtos/{pinterest_product_slug(product)}/"


def pinterest_item_from_product(product: dict, date_key: str, image_url: str) -> dict:
    rating = float(product.get("ratingStar") or 0)
    category = str(product.get("categoryName") or "Achados")
    description = (
        f"{category}: {product['name']}. Preço consultado: {product['price']}. "
        f"Avaliação informada: {rating:.1f}/5. Confira detalhes e disponibilidade na Vitrine Certeira. "
        "Conteúdo com link afiliado: podemos receber comissão por compras qualificadas."
    )
    return {
        "guid": f"vitrine-certeira-{date_key}-{product['id']}",
        "date": date_key,
        "title": str(product["name"])[:100],
        "description": description[:500],
        "link": pinterest_landing_url(product),
        "image": image_url,
    }


def populate_pinterest_daily_batch(
    products: list[dict],
    pinterest_state: dict,
    date_key: str,
    priority_product: dict | None = None,
) -> dict:
    """Add a staged daily Pinterest batch, keeping product IDs unique across days."""
    products = [
        normalize_product_category(product)
        for product in products
        if isinstance(product, dict)
    ]
    if isinstance(priority_product, dict):
        priority_product = normalize_product_category(priority_product)

    items = pinterest_state.get("items", [])
    if not isinstance(items, list):
        items = []

    daily_limit = int(
        pinterest_state.get("dailyPinLimit", PINTEREST_INITIAL_DAILY_PIN_LIMIT)
    )
    if daily_limit not in PINTEREST_ALLOWED_DAILY_PIN_LIMITS:
        raise ValueError(
            "Limite diário do Pinterest inválido. Use 40, 80, 120 ou 200 Pins."
        )

    pinterest_state.setdefault("dailyPinLimit", PINTEREST_INITIAL_DAILY_PIN_LIMIT)
    pinterest_state.setdefault("rampStartDate", date_key)
    pinterest_state.setdefault("rampStageStartedDate", date_key)
    pinterest_state.setdefault("rampStage", f"{daily_limit}_pins_per_day")

    used_ids = {
        str(product_id)
        for product_id in pinterest_state.get("usedProductIds", [])
        if str(product_id).strip()
    }
    # Migrate existing items: product IDs are kept in state, never in the public RSS.
    for item in items:
        if not isinstance(item, dict):
            continue
        product_id = str(item.get("productId") or "").strip()
        if not product_id:
            guid_parts = str(item.get("guid") or "").split("-", 5)
            if len(guid_parts) == 6:
                product_id = guid_parts[5]
        if product_id:
            used_ids.add(product_id)

    products_by_id = {
        str(product.get("id")): product
        for product in products
        if isinstance(product, dict) and product.get("id")
    }
    priority_id = str(priority_product.get("id")) if isinstance(priority_product, dict) else ""

    # Enforce the active daily cap even when an earlier feed already contains
    # more Pins for the current date. Keep the strongest products first.
    historical_items = [
        item for item in items
        if isinstance(item, dict) and str(item.get("date")) != date_key
    ]
    today_items = [
        item for item in items
        if isinstance(item, dict) and str(item.get("date")) == date_key
    ]

    def current_item_score(item: dict) -> tuple[int, float, str]:
        product_id = str(item.get("productId") or "")
        if not product_id:
            guid_parts = str(item.get("guid") or "").split("-", 5)
            product_id = guid_parts[5] if len(guid_parts) == 6 else ""
        product = products_by_id.get(product_id, {})
        return (
            0 if product_id == priority_id and priority_id else 1,
            -product_score(product) if product else 0.0,
            str(item.get("guid") or ""),
        )

    today_items.sort(key=current_item_score)
    today_items = today_items[:daily_limit]
    # Refresh links for today's existing RSS items as well as newly added items.
    # Older records may still carry category URLs from the previous strategy.
    for item in today_items:
        product_id = str(item.get("productId") or "").strip()
        if not product_id:
            guid_parts = str(item.get("guid") or "").split("-", 5)
            if len(guid_parts) == 6:
                product_id = guid_parts[5]
        product = products_by_id.get(product_id)
        if product and product_is_publishable(product):
            refreshed_pin = pinterest_item_from_product(
                product,
                str(item.get("date") or date_key),
                str(item.get("image") or product["image"]),
            )
            item["productId"] = product_id
            item["link"] = pinterest_landing_url(product)
            item["title"] = refreshed_pin["title"]
            item["description"] = refreshed_pin["description"]
    items = historical_items + today_items
    daily_count = len(today_items)

    # Every RSS destination must remain on the Vitrine Certeira domain.
    # Refresh historical items too when their product is still in the feed;
    # discard stale external affiliate URLs rather than sending visitors
    # straight to a marketplace.
    safe_items = []
    for item in items:
        if not isinstance(item, dict):
            continue
        product_id = str(item.get("productId") or "").strip()
        if not product_id:
            guid_parts = str(item.get("guid") or "").split("-", 5)
            if len(guid_parts) == 6:
                product_id = guid_parts[5]
        product = products_by_id.get(product_id)
        if product and product_is_publishable(product):
            refreshed_pin = pinterest_item_from_product(
                product,
                str(item.get("date") or date_key),
                str(item.get("image") or product["image"]),
            )
            item["productId"] = product_id
            item["link"] = refreshed_pin["link"]
            item["title"] = refreshed_pin["title"]
            item["description"] = refreshed_pin["description"]
        if is_site_landing_url(item.get("link")):
            safe_items.append(item)
    items = safe_items

    candidates = []
    if isinstance(priority_product, dict):
        candidates.append(priority_product)
    candidates.extend(
        sorted(
            (item for item in products if isinstance(item, dict)),
            key=product_score,
            reverse=True,
        )
    )

    for product in candidates:
        if daily_count >= daily_limit:
            break
        if not product_is_publishable(product):
            continue
        product_id = str(product.get("id") or "").strip()
        if not product_id or product_id in used_ids:
            continue

        pin = pinterest_item_from_product(product, date_key, str(product["image"]))
        pin["productId"] = product_id
        items.append(pin)
        used_ids.add(product_id)
        daily_count += 1

    def rss_order(item: dict) -> tuple[str, float, str]:
        product_id = str(item.get("productId") or "")
        product = products_by_id.get(product_id, {})
        return (
            str(item.get("date", "")),
            -product_score(product) if product else 0.0,
            str(item.get("guid", "")),
        )

    pinterest_state["items"] = sorted(items, key=rss_order)[-PINTEREST_RSS_ITEMS:]
    pinterest_state["usedProductIds"] = sorted(used_ids)
    pinterest_state["dailyPinCount"] = daily_count
    pinterest_state["lastUpdated"] = datetime.now(ZoneInfo(TIMEZONE)).isoformat()
    return pinterest_state


def write_pinterest_rss(items: list[dict], destination: Path = PINTEREST_RSS_PATH) -> None:
    ET.register_namespace("media", "http://search.yahoo.com/mrss/")
    rss = ET.Element("rss", {"version": "2.0"})
    channel = ET.SubElement(rss, "channel")
    ET.SubElement(channel, "title").text = "Vitrine Certeira — Achados que valem a pena"
    ET.SubElement(channel, "link").text = SITE_URL
    ET.SubElement(channel, "description").text = (
        "Seleção diária de produtos úteis, ofertas e recomendações da Vitrine Certeira. "
        "Conteúdo de afiliados identificado e direcionado ao nosso site."
    )
    ET.SubElement(channel, "language").text = "pt-BR"
    ET.SubElement(channel, "lastBuildDate").text = format_datetime(datetime.now(timezone.utc))

    for entry in sorted(items, key=lambda item: str(item.get("date", "")))[-PINTEREST_RSS_ITEMS:]:
        if not is_site_landing_url(entry.get("link")):
            raise ValueError(
                "Pin bloqueado: o destino precisa ser HTTPS no domínio vitrinecerteira.com.br, "
                "sem parâmetros de tracking ou redirecionamento externo."
            )
        item = ET.SubElement(channel, "item")
        ET.SubElement(item, "title").text = str(entry["title"])
        ET.SubElement(item, "description").text = str(entry["description"])
        ET.SubElement(item, "link").text = str(entry["link"])
        ET.SubElement(item, "guid", {"isPermaLink": "false"}).text = str(entry["guid"])
        try:
            published = datetime.fromisoformat(str(entry["date"])).replace(tzinfo=ZoneInfo(TIMEZONE))
        except ValueError:
            published = datetime.now(ZoneInfo(TIMEZONE))
        ET.SubElement(item, "pubDate").text = format_datetime(published)
        ET.SubElement(item, "enclosure", {
            "url": str(entry["image"]),
            "length": "0",
            "type": "image/jpeg",
        })
        ET.SubElement(item, "{http://search.yahoo.com/mrss/}content", {
            "url": str(entry["image"]),
            "medium": "image",
        })

    destination.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(rss).write(destination, encoding="utf-8", xml_declaration=True)


def load_state() -> dict:
    return load_json(STATE_PATH, {"published": [], "lastRun": None})


def save_state(state: dict) -> None:
    save_json(STATE_PATH, state)


def prepare(manifest_path: Path, requested_slot: str = "auto") -> None:
    feed = load_json(FEED_PATH, {})
    state = normalize_state_slots(load_state())
    now = datetime.now(ZoneInfo(TIMEZONE))
    slot = resolve_slot(now, requested_slot)
    product = choose_product(feed, state, now=now, slot=slot)
    product_id = re.sub(r"[^a-zA-Z0-9_-]", "-", str(product["id"]))
    date_key = now.date().isoformat()
    image_path = ASSET_DIR / f"{date_key}-{slot}-{product_id}.jpg"
    story_path = ASSET_DIR / f"{date_key}-{slot}-{product_id}-story.jpg"
    render_creative(product, image_path, 1080, 1350)
    render_creative(product, story_path, 1080, 1920, story_mode=True)

    relative_image = image_path.relative_to(ROOT).as_posix()
    image_url = f"{SITE_BASE}/{relative_image}"
    relative_story = story_path.relative_to(ROOT).as_posix()
    story_url = f"{SITE_BASE}/{relative_story}"
    existing_entry = next(
        (
            entry for entry in state.get("published", [])
            if entry.get("date") == date_key and entry.get("slot") == slot
        ),
        None,
    )
    if existing_entry is None:
        existing_entry = {
            "date": date_key,
            "slot": slot,
            "productId": str(product["id"]),
            "preparedAt": now.isoformat(),
            "channels": {},
        }
        state.setdefault("published", []).append(existing_entry)
    else:
        existing_entry["slot"] = slot
        existing_entry["productId"] = str(product["id"])
    save_state(state)

    pinterest_state = load_json(PINTEREST_STATE_PATH, {"items": [], "usedProductIds": []})
    pinterest_item = {}
    if PINTEREST_RSS_PUBLISHING_ENABLED:
        pinterest_state = populate_pinterest_daily_batch(
            feed.get("products", []),
            pinterest_state,
            date_key,
            priority_product=product,
        )
        pinterest_item = next(
            (
                item for item in pinterest_state["items"]
                if item.get("guid") == f"vitrine-certeira-{date_key}-{product['id']}"
            ),
            {},
        )
        save_json(PINTEREST_STATE_PATH, pinterest_state)
        write_pinterest_rss(pinterest_state["items"])
    else:
        log("Pinterest pausado: RSS e fila de Pins preservados sem novas entradas.")

    # The permanent link-in-bio page contains all unique offers selected today.
    products_by_id = {str(item.get("id")): item for item in feed.get("products", []) if isinstance(item, dict)}
    todays_offers = []
    for entry in state.get("published", []):
        if str(entry.get("date")) != date_key:
            continue
        stored_product = products_by_id.get(str(entry.get("productId")))
        if stored_product and product_is_publishable(stored_product):
            offer = dict(stored_product)
            offer["slot"] = entry.get("slot") or "morning"
            todays_offers.append(offer)
    build_daily_offer_page(todays_offers)

    manifest = {
        "date": date_key,
        "slot": slot,
        "slotLabel": SLOT_LABELS[slot],
        "createdAt": now.isoformat(),
        "productId": str(product["id"]),
        "product": product,
        "caption": build_caption(product),
        "imagePath": relative_image,
        "imageUrl": image_url,
        "storyImagePath": relative_story,
        "storyImageUrl": story_url,
        "pinterestRssPath": str(PINTEREST_RSS_PATH.relative_to(ROOT)),
        "pinterestRssUrl": f"{SITE_BASE}/pinterest-rss.xml",
        "dailyOfferPage": f"{SITE_BASE}/vitrine/",
        "pinterestLink": pinterest_item.get("link", ""),
        "siteUrl": SITE_URL,
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    log(f"Conteúdo preparado para {product['name']} ({SLOT_LABELS[slot]}).")
    log(f"Ofertas de hoje na página /vitrine/: {len(todays_offers)}.")
    log(f"Imagem gerada: {relative_image}")
    if PINTEREST_RSS_PUBLISHING_ENABLED:
        log(f"Feed RSS do Pinterest atualizado: {PINTEREST_RSS_PATH.relative_to(ROOT)}")
    else:
        log("Feed RSS do Pinterest mantido congelado durante a revisão do domínio.")
    log(f"Manifesto: {manifest_path}")


def graph_api_request(method: str, path: str, token: str, params: dict | None = None) -> dict:
    endpoint = f"{META_GRAPH_BASE}/{path.lstrip('/')}"
    params = params or {}
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
        "User-Agent": "VitrineCerteiraSocialPublisher/1.0",
    }
    data = None
    if method.upper() == "GET":
        query = urllib.parse.urlencode(params)
        url = f"{endpoint}?{query}" if query else endpoint
    else:
        url = endpoint
        data = urllib.parse.urlencode(params).encode("utf-8")
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    request = urllib.request.Request(url, data=data, method=method.upper(), headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            payload = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:1200]
        try:
            error_json = json.loads(body)
            error = error_json.get("error", {})
            message = error.get("message") or body
            code = error.get("code")
            subcode = error.get("error_subcode")
            raise RuntimeError(f"Meta Graph API HTTP {exc.code} (code={code}, subcode={subcode}): {message}") from exc
        except json.JSONDecodeError:
            raise RuntimeError(f"Meta Graph API HTTP {exc.code}: {body}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Falha ao acessar Meta Graph API: {exc.reason}") from exc
    try:
        result = json.loads(payload) if payload else {}
    except json.JSONDecodeError as exc:
        raise RuntimeError("Meta Graph API retornou uma resposta JSON inválida.") from exc
    if isinstance(result, dict) and result.get("error"):
        error = result["error"]
        raise RuntimeError(
            f"Meta Graph API error (code={error.get('code')}): {error.get('message', 'erro sem descrição')}"
        )
    return result if isinstance(result, dict) else {}


def wait_for_container(container_id: str, token: str, max_attempts: int = 24, delay_seconds: int = 5) -> None:
    for attempt in range(1, max_attempts + 1):
        result = graph_api_request(
            "GET",
            container_id,
            token,
            {"fields": "status_code"},
        )
        status = str(result.get("status_code") or "").upper()
        if status == "FINISHED":
            return
        if status in {"ERROR", "EXPIRED"}:
            raise RuntimeError(f"Contêiner de mídia retornou status {status}.")
        if status not in {"IN_PROGRESS", "PUBLISHED", ""}:
            raise RuntimeError(f"Status inesperado do contêiner de mídia: {status}")
        if attempt < max_attempts:
            time.sleep(delay_seconds)
    raise TimeoutError("A Meta não concluiu o processamento da imagem no tempo esperado.")

def verify_instagram_asset(instagram_user_id: str, token: str) -> dict:
    """Verify the system-user token can see the exact Instagram asset assigned to the app.

    Unified Login tokens represent a Business Integration System User, not the
    Instagram profile itself. Therefore use /me/assigned_instagram_accounts
    instead of treating /{ig_user_id} as the token identity.
    """
    result = graph_api_request(
        "GET",
        "me/assigned_instagram_accounts",
        token,
        {},
    )
    accounts = result.get("data", [])
    if not isinstance(accounts, list):
        raise RuntimeError("A Meta retornou uma lista inválida de contas atribuídas.")
    target_id = str(instagram_user_id).strip()
    account = next(
        (item for item in accounts if isinstance(item, dict) and str(item.get("id", "")) == target_id),
        None,
    )
    if account is None:
        raise RuntimeError(
            "A conta configurada em META_IG_USER_ID não aparece entre os ativos Instagram atribuídos ao token do usuário do sistema."
        )

    # The assigned-accounts edge documents no query parameters. Read the IG
    # node separately to validate its username before publishing.
    profile = graph_api_request(
        "GET",
        target_id,
        token,
        {"fields": "id,username"},
    )
    username = str(profile.get("username") or "").lstrip("@").lower()
    if username and username != EXPECTED_INSTAGRAM_USERNAME:
        raise RuntimeError(
            f"Token autorizado para @{username}, mas o fluxo espera @{EXPECTED_INSTAGRAM_USERNAME}; publicação bloqueada."
        )
    return profile


def public_asset_urls(manifest: dict, mode: str = "all") -> list[str]:
    """Return the URLs required by one channel, keeping Instagram independent from Pinterest RSS."""
    key_sets = {
        "all": ("imageUrl", "storyImageUrl", "pinterestRssUrl", "dailyOfferPage"),
        "instagram": ("imageUrl", "storyImageUrl", "dailyOfferPage"),
        "pinterest": ("pinterestRssUrl",),
    }
    if mode not in key_sets:
        raise ValueError(f"Modo de verificacao de arquivos invalido: {mode}")
    urls = [manifest.get(key) for key in key_sets[mode]]
    if not all(safe_http_url(url) for url in urls):
        raise ValueError("Manifesto não contém URLs públicas HTTPS válidas para este canal.")
    return urls


def verify_public_assets(
    manifest_path: Path,
    mode: str = "all",
    attempts: int = 12,
    delay_seconds: int = 5,
) -> None:
    manifest = load_json(manifest_path, {})
    urls = public_asset_urls(manifest, mode=mode)
    last_error = None
    for attempt in range(1, attempts + 1):
        try:
            for url in urls:
                request = urllib.request.Request(url, headers={"User-Agent": "VitrineCerteiraSocialPublisher/1.0"})
                try:
                    with urllib.request.urlopen(request, timeout=8) as response:
                        if response.status < 200 or response.status >= 300:
                            raise RuntimeError(f"HTTP {response.status} em {url}")
                        content_type = response.headers.get("Content-Type", "").lower()
                        if url.endswith(".jpg") and "image/" not in content_type:
                            raise RuntimeError(f"URL da imagem não retornou conteúdo de imagem: {content_type}")
                        if url.endswith(".xml") and "xml" not in content_type and "text/" not in content_type:
                            raise RuntimeError(f"URL do RSS não retornou XML: {content_type}")
                except Exception as exc:
                    raise RuntimeError(f"Falha ao verificar {url}: {exc}") from exc
            if mode == "pinterest":
                log("Feed RSS do Pinterest está público no domínio da Vitrine Certeira.")
            elif mode == "instagram":
                log("Imagens e página de ofertas do Instagram estão públicas no domínio da Vitrine Certeira.")
            else:
                log("Imagem, página de ofertas e feed RSS já estão públicos no domínio da Vitrine Certeira.")
            return
        except Exception as exc:
            last_error = exc
            if attempt < attempts:
                log(f"Aguardando publicação dos arquivos ({attempt}/{attempts}): {exc}")
                time.sleep(delay_seconds)
    raise RuntimeError(f"Arquivos do canal {mode} ainda não estão acessíveis publicamente: {last_error}")


def publish_instagram(manifest_path: Path) -> int:
    token = os.environ.get("META_IG_ACCESS_TOKEN", "").strip()
    instagram_user_id = os.environ.get("META_IG_USER_ID", "").strip()
    if not token or not instagram_user_id:
        log("PUBLICAÇÃO NÃO EXECUTADA: configure META_IG_ACCESS_TOKEN e META_IG_USER_ID nos GitHub Secrets.")
        return 0

    manifest = load_json(manifest_path, {})
    if not manifest.get("productId") or not safe_http_url(manifest.get("imageUrl")):
        raise ValueError("Manifesto incompleto ou mídia pública inválida.")
    if not str(manifest.get("caption") or "").strip() or "Aviso de afiliado" not in manifest["caption"]:
        raise ValueError("Aviso de afiliado ausente; publicação bloqueada.")
    slot = str(manifest.get("slot") or resolve_slot(
        datetime.fromisoformat(str(manifest.get("createdAt")).replace("Z", "+00:00")),
        "auto",
    ))
    if slot not in SLOT_ORDER:
        raise ValueError("Manifesto contém um horário de publicação inválido.")

    state = normalize_state_slots(load_state())
    entry = next(
        (
            item for item in state.get("published", [])
            if item.get("date") == manifest["date"] and item.get("slot") == slot
        ),
        None,
    )
    if entry is None:
        entry = {
            "date": manifest["date"],
            "slot": slot,
            "productId": str(manifest["productId"]),
            "channels": {},
        }
        state.setdefault("published", []).append(entry)
    if str(entry.get("productId")) != str(manifest["productId"]):
        raise RuntimeError("O produto do manifesto não corresponde ao produto reservado para este horário.")
    channels = entry.setdefault("channels", {})
    previous = channels.get("instagram", {})
    previous_status = str(previous.get("status") if isinstance(previous, dict) else previous)
    if previous_status == "published":
        log(f"Instagram ({SLOT_LABELS[slot]}): esta oferta já foi publicada; evitando duplicação.")
        return 0
    if previous_status in {"publishing", "container_created", "review_required"}:
        log(f"Instagram ({SLOT_LABELS[slot]}): existe uma tentativa sem confirmação final. Publicação bloqueada para evitar duplicação.")
        return 0

    # Lock this slot before the network call. Ambiguous failures require manual
    # review instead of blindly repeating a potentially successful publication.
    channels["instagram"] = {
        "status": "publishing",
        "attemptedAt": datetime.now(timezone.utc).isoformat(),
    }
    save_state(state)

    try:
        verify_instagram_asset(instagram_user_id, token)

        container = graph_api_request(
            "POST",
            f"{instagram_user_id}/media",
            token,
            {
                "image_url": manifest["imageUrl"],
                "caption": manifest["caption"],
            },
        )
        container_id = str(container.get("id") or "")
        if not container_id:
            raise RuntimeError("A Meta não retornou o ID do contêiner de imagem.")
        channels["instagram"]["containerId"] = container_id
        channels["instagram"]["status"] = "container_created"
        save_state(state)

        wait_for_container(container_id, token)
        channels["instagram"]["status"] = "publishing"
        save_state(state)

        published = graph_api_request(
            "POST",
            f"{instagram_user_id}/media_publish",
            token,
            {"creation_id": container_id},
        )
        media_id = str(published.get("id") or "")
        if not media_id:
            raise RuntimeError("A Meta não confirmou o ID da publicação.")
        channels["instagram"] = {
            "status": "published",
            "mediaId": media_id,
            "containerId": container_id,
            "publishedAt": datetime.now(timezone.utc).isoformat(),
        }
        try:
            media = graph_api_request("GET", media_id, token, {"fields": "id,permalink,timestamp"})
            if media.get("permalink"):
                channels["instagram"]["permalink"] = media["permalink"]
        except Exception as permalink_error:
            log(f"Publicação realizada; não foi possível consultar o permalink: {permalink_error}")
        save_state(state)
        log(f"Instagram ({SLOT_LABELS[slot]}): publicação confirmada pela Meta. Media ID: {media_id}")
        return 0
    except Exception as exc:
        channels["instagram"] = {
            "status": "review_required",
            "error": str(exc)[:1000],
            "attemptedAt": datetime.now(timezone.utc).isoformat(),
        }
        save_state(state)
        raise RuntimeError(
            "Publicação no Instagram não foi confirmada. O estado foi bloqueado para evitar posts duplicados; confira o perfil antes de tentar novamente. "
            + str(exc)
        ) from exc



def publish_instagram_story(manifest_path: Path) -> int:
    """Publish one daily Story in the afternoon slot, without creating feed duplicates."""
    token = os.environ.get("META_IG_ACCESS_TOKEN", "").strip()
    instagram_user_id = os.environ.get("META_IG_USER_ID", "").strip()
    if not token or not instagram_user_id:
        log("STORY NÃO PUBLICADO: configure META_IG_ACCESS_TOKEN e META_IG_USER_ID nos GitHub Secrets.")
        return 0

    manifest = load_json(manifest_path, {})
    if not manifest.get("productId") or not safe_http_url(manifest.get("storyImageUrl")):
        raise ValueError("Manifesto sem produto ou imagem pública válida para o Story.")
    slot = str(manifest.get("slot") or "")
    if slot != "afternoon":
        log(f"Story diário: slot {SLOT_LABELS.get(slot, slot)} ignorado; publicação reservada para a tarde.")
        return 0

    state = normalize_state_slots(load_state())
    entry = next(
        (
            item for item in state.get("published", [])
            if item.get("date") == manifest.get("date") and item.get("slot") == slot
        ),
        None,
    )
    if entry is None or str(entry.get("productId")) != str(manifest["productId"]):
        raise RuntimeError("O Story não corresponde à oferta reservada para o slot da tarde.")
    channels = entry.setdefault("channels", {})
    previous = channels.get("instagramStory", {})
    previous_status = str(previous.get("status") if isinstance(previous, dict) else previous)
    if previous_status == "published":
        log("Story do Instagram: publicação diária já confirmada; evitando duplicação.")
        return 0
    if previous_status in {"publishing", "container_created", "review_required"}:
        log("Story do Instagram: existe uma tentativa anterior sem confirmação segura. Publicação bloqueada para evitar duplicação.")
        return 0

    channels["instagramStory"] = {
        "status": "publishing",
        "attemptedAt": datetime.now(timezone.utc).isoformat(),
    }
    save_state(state)

    try:
        verify_instagram_asset(instagram_user_id, token)
        container = graph_api_request(
            "POST",
            f"{instagram_user_id}/media",
            token,
            {
                "media_type": "STORIES",
                "image_url": manifest["storyImageUrl"],
            },
        )
        container_id = str(container.get("id") or "")
        if not container_id:
            raise RuntimeError("A Meta não retornou o ID do contêiner do Story.")
        channels["instagramStory"]["containerId"] = container_id
        channels["instagramStory"]["status"] = "container_created"
        save_state(state)

        wait_for_container(container_id, token)
        channels["instagramStory"]["status"] = "publishing"
        save_state(state)

        published = graph_api_request(
            "POST",
            f"{instagram_user_id}/media_publish",
            token,
            {"creation_id": container_id},
        )
        media_id = str(published.get("id") or "")
        if not media_id:
            raise RuntimeError("A Meta não confirmou o ID da publicação do Story.")
        channels["instagramStory"] = {
            "status": "published",
            "mediaId": media_id,
            "containerId": container_id,
            "publishedAt": datetime.now(timezone.utc).isoformat(),
        }
        save_state(state)
        log(f"Story do Instagram: publicação confirmada pela Meta. Media ID: {media_id}")
        return 0
    except Exception as exc:
        channels["instagramStory"] = {
            "status": "review_required",
            "error": str(exc)[:1000],
            "attemptedAt": datetime.now(timezone.utc).isoformat(),
        }
        save_state(state)
        raise RuntimeError(
            "A publicação do Story não foi confirmada. O estado foi bloqueado para evitar duplicação; confira o Instagram antes de tentar novamente. "
            + str(exc)
        ) from exc

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command",
        choices=("prepare", "verify-assets", "verify-instagram-assets", "verify-rss", "publish-instagram", "publish-instagram-story"),
    )
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--slot", choices=("auto", *SLOT_ORDER), default="auto")
    args = parser.parse_args()
    try:
        if args.command == "prepare":
            prepare(args.manifest, requested_slot=args.slot)
            return 0
        if args.command == "verify-assets":
            verify_public_assets(args.manifest, mode="all")
            return 0
        if args.command == "verify-instagram-assets":
            verify_public_assets(args.manifest, mode="instagram")
            return 0
        if args.command == "verify-rss":
            verify_public_assets(args.manifest, mode="pinterest")
            return 0
        if args.command == "publish-instagram-story":
            return publish_instagram_story(args.manifest)
        return publish_instagram(args.manifest)
    except Exception as exc:
        log(f"ERRO: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
