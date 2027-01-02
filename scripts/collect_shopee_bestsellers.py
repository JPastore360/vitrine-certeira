#!/usr/bin/env python3
"""Daily Shopee bestseller collector for Vitrine Certeira.

Collects by Shopee Affiliate Open API productOfferV2 sorted by sales,
validates affiliate link/image/price/sales/rating/commission, deduplicates
against the existing HTML catalog and feed, then appends up to DAILY_TARGET products
per scheduled run when enough high-quality candidates are available.
"""
import difflib
import hashlib
import html as html_lib
import json
import math
import os
import re
import time
import unicodedata
import urllib.error
import urllib.request
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from zoneinfo import ZoneInfo

from product_taxonomy import classify_product_category

ROOT = Path(__file__).resolve().parents[1]
FEED_FILE = ROOT / "data" / "shopee-products.json"
REPORT_FILE = ROOT / "data" / "shopee-bestsellers-report.json"
HTML_FILE = ROOT / "index.html"
ENDPOINT = "https://open-api.affiliate.shopee.com.br/graphql"
USER_AGENT = "VitrineCerteiraBestsellers/1.0"

try:
    DAILY_TARGET = int(os.environ.get("SHOPEE_TARGET_PRODUCTS", "100"))
except ValueError as exc:
    raise SystemExit("SHOPEE_TARGET_PRODUCTS precisa ser um número inteiro.") from exc

if not 1 <= DAILY_TARGET <= 500:
    raise SystemExit("SHOPEE_TARGET_PRODUCTS deve ficar entre 1 e 500.")

ALLOW_SUPPLEMENTAL = os.environ.get("SHOPEE_ALLOW_SUPPLEMENTAL", "").strip().lower() == "true"
RESULTS_PER_KEYWORD = 50
MIN_SALES = 100
MIN_RATING = 4.5
MIN_COMMISSION = 0.0001
REQUEST_PAUSE = 0.8

# Category discovery terms cover the current Vitrine Certeira sections.
SEARCHES = [
    # Tecnologia e áudio
    ("tech", "Tecnologia", "fone bluetooth"),
    ("tech", "Tecnologia", "celular smartphone"),
    ("tech", "Tecnologia", "smartwatch"),
    ("tech", "Tecnologia", "carregador usb c"),
    ("tech", "Tecnologia", "power bank"),
    ("tech", "Tecnologia", "camera wifi"),
    # Casa, cozinha e organização
    ("casa", "Casa & Cozinha", "utensilios cozinha"),
    ("casa", "Casa & Cozinha", "liquidificador"),
    ("casa", "Casa & Cozinha", "organizadores casa"),
    ("casa", "Casa & Cozinha", "air fryer"),
    ("casa", "Casa & Cozinha", "limpeza"),
    # Ferramentas, games, beleza e automotivo
    ("tools", "Ferramentas", "ferramentas eletricas"),
    ("tools", "Ferramentas", "kit ferramentas"),
    ("games", "Games", "controle gamer"),
    ("games", "Games", "mouse teclado gamer"),
    ("perfume", "Perfumes", "perfume feminino"),
    ("beauty", "Beleza & Skincare", "skincare"),
    ("beauty", "Beleza & Skincare", "protetor solar facial"),
    ("beauty", "Beleza & Skincare", "serum facial"),
    ("auto", "Automotivo", "acessorios automotivos"),
    ("auto", "Automotivo", "acessorios moto"),
    # Agro, utilidades e fitness
    ("agro", "Agro", "jardinagem ferramentas"),
    ("agro", "Agro", "irrigacao jardim"),
    ("util", "Utilidades", "utilidades domesticas"),
    ("util", "Utilidades", "organizacao"),
    ("fitness", "Academia & Fitness", "halteres musculacao"),
    ("fitness", "Academia & Fitness", "kit academia em casa"),
    ("fitness", "Academia & Fitness", "elastico faixa treino"),
    ("fitness", "Academia & Fitness", "barra de porta musculacao"),
    ("fitness", "Academia & Fitness", "tapete yoga"),
    ("fitness", "Academia & Fitness", "luvas academia"),
    ("fitness", "Academia & Fitness", "corda pular"),
    ("fitness", "Academia & Fitness", "garrafa shaker"),
    ("fitness", "Academia & Fitness", "banco supino"),
    ("fitness", "Academia & Fitness", "acessorios fitness"),
    # Termos adicionais para diversificar resultados e reduzir dependência de poucas buscas.
    ("tech", "Tecnologia", "caixa de som bluetooth"),
    ("tech", "Tecnologia", "hub usb adaptador"),
    ("tech", "Tecnologia", "suporte celular mesa"),
    ("tech", "Tecnologia", "camera seguranca wifi"),
    ("casa", "Casa & Cozinha", "panela antiaderente"),
    ("casa", "Casa & Cozinha", "luminaria led"),
    ("casa", "Casa & Cozinha", "ventilador mesa"),
    ("casa", "Casa & Cozinha", "potes hermeticos"),
    ("casa", "Casa & Cozinha", "organizadores banheiro"),
    ("tools", "Ferramentas", "parafusadeira bateria"),
    ("tools", "Ferramentas", "kit ferramentas eletricas"),
    ("games", "Games", "headset gamer"),
    ("games", "Games", "acessorios gamer celular"),
    ("perfume", "Perfumes", "perfume masculino"),
    ("auto", "Automotivo", "limpeza automotiva"),
    ("auto", "Automotivo", "suporte celular moto"),
    ("auto", "Automotivo", "carregador veicular"),
    ("auto", "Automotivo", "lampada farol moto"),
    ("agro", "Agro", "pulverizador agricola"),
    ("agro", "Agro", "mangueira jardim"),
    ("agro", "Agro", "rocadeira"),
    ("fitness", "Academia & Fitness", "colchonete exercicios"),
    ("fitness", "Academia & Fitness", "bolsa fitness"),
]

STOP_WORDS = {
    "a", "o", "as", "os", "de", "do", "da", "dos", "das", "em", "no", "na",
    "nos", "nas", "com", "para", "por", "e", "ou", "um", "uma", "kit",
    "original", "novo", "nova", "oficial", "oferta", "promocao",
}


def set_output(name, value):
    output_path = os.environ.get("GITHUB_OUTPUT")
    if output_path:
        with open(output_path, "a", encoding="utf-8") as output:
            output.write(f"{name}={value}\n")


def local_today():
    return datetime.now(ZoneInfo("America/Sao_Paulo")).date().isoformat()


def load_json(path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def normalize(value):
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def title_tokens(value):
    return {
        item for item in normalize(value).split()
        if item not in STOP_WORDS and len(item) > 1
    }


def is_duplicate_selected(candidate, selected_names):
    for name in selected_names:
        jaccard, common, sequence = title_similarity(candidate, name)
        # Keep distinct models/variants while catching reordered or seller-suffixed titles.
        if common >= 3 and (jaccard >= 0.78 or sequence >= 0.95):
            return True
    return False


def normalize_url(value):
    """Canonicalize URLs so tracking parameters do not create duplicate listings."""
    raw = str(value or "").strip()
    if not raw:
        return ""
    try:
        parsed = urlsplit(raw)
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
            return raw.rstrip("/")
        host = parsed.netloc.lower()
        if host.startswith("www."):
            host = host[4:]
        tracking = {
            "ref", "ref_", "tag", "linkcode", "linkid", "ascsubtag",
            "btn_type", "btn_ref", "utm_source", "utm_medium", "utm_campaign",
            "utm_content", "utm_term", "tracking_id", "sp_atk",
        }
        query = [
            (key, val) for key, val in parse_qsl(parsed.query, keep_blank_values=True)
            if key.lower() not in tracking and not key.lower().startswith("utm_")
        ]
        query.sort()
        path = parsed.path.rstrip("/") or "/"
        return urlunsplit((parsed.scheme.lower(), host, path, urlencode(query), ""))
    except (TypeError, ValueError):
        return raw.rstrip("/")


def title_similarity(candidate, existing):
    candidate_tokens = title_tokens(candidate)
    existing_tokens = title_tokens(existing)
    if not candidate_tokens or not existing_tokens:
        return 0.0, 0, 0.0
    common = len(candidate_tokens & existing_tokens)
    jaccard = common / max(1, len(candidate_tokens | existing_tokens))
    sequence = difflib.SequenceMatcher(
        None, normalize(candidate), normalize(existing)
    ).ratio()
    return jaccard, common, sequence


def has_conflicting_specs(candidate, existing):
    """Do not merge titles that advertise different measurable product variants."""
    units = r"(?:gb|tb|mb|mah|ml|kg|g|w|v|cm|mm|pol|polegadas|hz|l|pcs|un)"
    pattern = re.compile(r"\b\d+(?:[.,]\d+)?\s?" + units + r"\b", re.I)
    left = {normalize(item).replace(" ", "") for item in pattern.findall(str(candidate or ""))}
    right = {normalize(item).replace(" ", "") for item in pattern.findall(str(existing or ""))}
    return bool(left and right and left.isdisjoint(right))


def is_duplicate_name(candidate, existing_names):
    """Conservative title match; do not merge distinct capacity/size/power variants."""
    candidate_normalized = normalize(candidate)
    if not candidate_normalized:
        return False
    for name in existing_names:
        existing_normalized = normalize(name)
        if not existing_normalized:
            continue
        if candidate_normalized == existing_normalized:
            return True
        if has_conflicting_specs(candidate, name):
            continue
        jaccard, common, sequence = title_similarity(candidate, name)
        if common >= 3 and (jaccard >= 0.78 or sequence >= 0.93):
            return True
    return False


def is_duplicate_image_name(candidate_name, candidate_image, known_image_names):
    """Use image as supporting evidence, never as a standalone duplicate key."""
    image_key = normalize_url(candidate_image)
    if not image_key:
        return False
    for known_name in known_image_names.get(image_key, []):
        jaccard, common, sequence = title_similarity(candidate_name, known_name)
        if common >= 4 and (jaccard >= 0.72 or (common >= 6 and jaccard >= 0.40) or sequence >= 0.84):
            return True
    return False


def to_number(value):
    try:
        return float(Decimal(str(value)))
    except (InvalidOperation, ValueError, TypeError):
        return 0.0


def format_brl(value):
    amount = Decimal(str(value)).quantize(Decimal("0.01"))
    return "R$ " + f"{amount:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def signed_graphql(app_id, secret, query):
    body = json.dumps({"query": query}, separators=(",", ":"), ensure_ascii=False)
    last_error = None
    for attempt in range(4):
        timestamp = str(int(time.time()))
        signature = hashlib.sha256(
            (app_id + timestamp + body + secret).encode("utf-8")
        ).hexdigest()
        authorization = (
            f"SHA256 Credential={app_id}, Timestamp={timestamp}, Signature={signature}"
        )
        request = urllib.request.Request(
            ENDPOINT,
            data=body.encode("utf-8"),
            headers={
                "Authorization": authorization,
                "Content-Type": "application/json",
                "User-Agent": USER_AGENT,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=25) as response:
                payload = json.loads(response.read().decode("utf-8", errors="replace"))
            if payload.get("errors"):
                messages = [
                    item.get("message", "Erro GraphQL")
                    for item in payload["errors"]
                ]
                last_error = " | ".join(messages)
                retryable = any(
                    marker in last_error.lower()
                    for marker in ("system error", "rate limit", "temporarily")
                )
                if retryable and attempt < 3:
                    wait = 2 ** attempt
                    print(f"  Erro temporário da Shopee; nova tentativa em {wait}s.")
                    time.sleep(wait)
                    continue
                raise RuntimeError("Shopee GraphQL: " + last_error)
            return payload
        except urllib.error.HTTPError as exc:
            body_text = exc.read().decode("utf-8", errors="replace")
            last_error = f"HTTP {exc.code}: {body_text[:400]}"
            if exc.code in (429, 500, 502, 503, 504) and attempt < 3:
                wait = 2 ** attempt
                print(f"  HTTP {exc.code}; nova tentativa em {wait}s.")
                time.sleep(wait)
                continue
            raise RuntimeError(last_error) from exc
        except urllib.error.URLError as exc:
            last_error = str(exc.reason)
            if attempt < 3:
                time.sleep(2 ** attempt)
                continue
            raise RuntimeError(f"Falha de conexão Shopee: {last_error}") from exc
    raise RuntimeError(last_error or "Falha desconhecida ao consultar Shopee.")


def fetch_keyword(app_id, secret, keyword):
    # One top-50 page per keyword keeps the free API workload bounded.
    # The keyword set spans categories; the daily ranking still screens and deduplicates
    # all candidates before applying the 100-product cap.
    collected = []
    for page in (1,):
        query = """{
          productOfferV2(
            keyword: %s,
            sortType: 2,
            page: %d,
            limit: %d
          ) {
            nodes {
              itemId
              productName
              productLink
              offerLink
              imageUrl
              priceMin
              priceMax
              priceDiscountRate
              sales
              ratingStar
              commissionRate
              shopId
              shopName
            }
            pageInfo { page limit hasNextPage }
          }
        }""" % (json.dumps(keyword, ensure_ascii=False), page, RESULTS_PER_KEYWORD)
        response = signed_graphql(app_id, secret, query)
        result = ((response.get("data") or {}).get("productOfferV2") or {})
        nodes = result.get("nodes") or []
        collected.extend(nodes)
        page_info = result.get("pageInfo") or {}
        if not nodes or page_info.get("hasNextPage") is False:
            break
        time.sleep(REQUEST_PAUSE)
    return collected


def price_for(item):
    low = to_number(item.get("priceMin"))
    high = to_number(item.get("priceMax"))
    if low <= 0:
        return ""
    if high > low + 0.009:
        return f"{format_brl(low)} a {format_brl(high)}"
    return format_brl(low)


def affiliate_link_is_valid(value):
    return bool(re.match(r"^https://s\.shopee\.com\.br/[A-Za-z0-9]+$", str(value or ""), re.I))


def image_is_valid(value):
    return bool(re.match(r"^https://cf\.shopee\.com\.br/file/[A-Za-z0-9-]+$", str(value or ""), re.I))


def extract_existing_html_products():
    """Index manually seeded products and prerendered product cards in the homepage."""
    document = HTML_FILE.read_text(encoding="utf-8")
    match = re.search(r"const\s+products\s*=\s*\[(.*?)\n\s*\];", document, re.S)
    if not match:
        raise RuntimeError("Não encontrei o catálogo principal em index.html.")

    names, links, ids, product_links = [], set(), set(), set()
    image_name_pairs = []
    for block in re.split(r"\n\s*\{", match.group(1))[1:]:
        name = re.search(r'name\s*:\s*"([^"]+)"', block)
        link = re.search(r'affiliateUrl\s*:\s*"(https://[^"]+)"', block)
        product_link = re.search(r'productLink\s*:\s*"(https://[^"]+)"', block)
        image = re.search(r'image\s*:\s*"(https://[^"]+)"', block)
        item = re.search(r'(?:itemId|productId)\s*:\s*"?([0-9]+)"?', block)
        if name:
            names.append(html_lib.unescape(name.group(1)))
            if image:
                image_name_pairs.append((image.group(1), html_lib.unescape(name.group(1))))
        if link:
            links.add(normalize_url(link.group(1)))
        if product_link:
            product_links.add(normalize_url(product_link.group(1)))
        if item:
            ids.add(str(item.group(1)))

    # The homepage also contains thousands of static product cards generated from the feed.
    # Index those cards as well; the JS seed array above is not the complete catalogue.
    card_blocks = re.findall(
        r'<article\b(?=[^>]*\bproduct-card\b)[^>]*>(.*?)</article>',
        document,
        flags=re.I | re.S,
    )
    for block in card_blocks:
        title_match = re.search(r'<h[1-4]\b[^>]*>(.*?)</h[1-4]>', block, flags=re.I | re.S)
        title = html_lib.unescape(re.sub(r'<[^>]+>', ' ', title_match.group(1))).strip() if title_match else ""
        if title:
            names.append(title)
        for href in re.findall(r'<a\b[^>]*\bhref=["\'](https?://[^"\']+)["\']', block, flags=re.I):
            links.add(normalize_url(href))
        if title:
            for image in re.findall(r'<img\b[^>]*\bsrc=["\'](https?://[^"\']+)["\']', block, flags=re.I):
                image_name_pairs.append((image, title))

    return names, links, ids, product_links, image_name_pairs


def first_duplicate_reason(
    item_id,
    affiliate_link_key,
    product_link_key,
    name,
    image,
    existing_ids,
    existing_links,
    candidate_links,
    existing_product_links,
    candidate_product_links,
    existing_names,
    candidate_names,
    existing_image_names,
    candidate_image_names,
):
    """Return the first matching duplicate rule without changing rejection priority."""
    if affiliate_link_key in existing_links:
        return "affiliate_link_in_catalog"
    if affiliate_link_key in candidate_links:
        return "affiliate_link_repeated_in_run"
    if item_id in existing_ids:
        return "item_id_in_catalog"
    if product_link_key and product_link_key in existing_product_links:
        return "product_url_in_catalog"
    if product_link_key and product_link_key in candidate_product_links:
        return "product_url_repeated_in_run"
    if is_duplicate_name(name, existing_names + candidate_names):
        return "similar_title"
    if is_duplicate_image_name(name, image, existing_image_names):
        return "same_image_and_similar_title_in_catalog"
    if is_duplicate_image_name(name, image, candidate_image_names):
        return "same_image_and_similar_title_in_run"
    return None


def main():
    app_id = os.environ.get("SHOPEE_APP_ID", "").strip()
    secret = os.environ.get("SHOPEE_APP_SECRET", "").strip()
    if not app_id or not secret:
        raise SystemExit("Faltam SHOPEE_APP_ID ou SHOPEE_APP_SECRET nos GitHub Secrets.")

    feed = load_json(FEED_FILE, {
        "source": "Shopee Affiliate API - productOfferV2",
        "country": "BR",
        "products": [],
        "dailyBatches": [],
    })
    feed.setdefault("products", [])
    feed.setdefault("dailyBatches", [])
    today = local_today()
    today_products = [p for p in feed["products"] if p.get("addedAt") == today]
    already_added_today = len(today_products)
    run_target = DAILY_TARGET if ALLOW_SUPPLEMENTAL else max(0, DAILY_TARGET - already_added_today)
    report = {
        "date": today,
        "target": DAILY_TARGET,
        "alreadyAddedToday": already_added_today,
        "remainingTarget": run_target,
        "mode": "supplemental_bulk" if ALLOW_SUPPLEMENTAL else "daily",
        "added": 0,
        "searches": [],
        "selected": [],
        "rejected": {},
        "duplicateReasons": {},
        "duplicateReasonAccounting": "first_matching_rule; these counts sum to rejected.duplicate",
    }

    if run_target <= 0 and not ALLOW_SUPPLEMENTAL:
        print(f"A meta diária de {today} já foi atingida: {already_added_today}/{DAILY_TARGET} produtos.")
        print("Execução ignorada para evitar ultrapassar o limite diário.")
        set_output("products_added", "0")
        set_output("feed_changed", "false")
        return

    if already_added_today > 0 and not ALLOW_SUPPLEMENTAL:
        print(f"Completando a meta diária: {already_added_today}/{DAILY_TARGET} já incluídos; faltam {run_target}.")

    if today in feed["dailyBatches"] and ALLOW_SUPPLEMENTAL:
        print(f"Modo de lote extra habilitado para {today}; a coleta pode acrescentar novos produtos sem repetir os já existentes.")

    existing_names, existing_links, existing_ids, existing_product_links, html_image_pairs = extract_existing_html_products()
    feed_names = [p.get("name", "") for p in feed["products"] if p.get("name")]
    feed_links = {
        normalize_url(p.get("affiliateUrl")) for p in feed["products"] if p.get("affiliateUrl")
    }
    feed_product_links = {
        normalize_url(p.get("productLink")) for p in feed["products"] if p.get("productLink")
    }
    feed_ids = {
        str(p.get("itemId") or re.sub(r"^shopee-", "", str(p.get("id") or "")))
        for p in feed["products"]
        if p.get("itemId") or p.get("id")
    }
    all_names = list(dict.fromkeys(existing_names + feed_names))
    all_links = existing_links | feed_links
    all_product_links = existing_product_links | feed_product_links
    all_ids = existing_ids | feed_ids
    all_image_names = {}
    for product in feed["products"]:
        image_key = normalize_url(product.get("image"))
        product_name = str(product.get("name") or "").strip()
        if image_key and product_name:
            names_for_image = all_image_names.setdefault(image_key, [])
            if product_name not in names_for_image:
                names_for_image.append(product_name)
    for image_url, product_name in html_image_pairs:
        image_key = normalize_url(image_url)
        if image_key and product_name:
            names_for_image = all_image_names.setdefault(image_key, [])
            if product_name not in names_for_image:
                names_for_image.append(product_name)

    candidates = {}
    candidate_names = []
    candidate_links = set()
    candidate_product_links = set()
    candidate_image_names = {}
    search_errors = 0
    api_result_rows = 0
    api_item_ids_seen = set()
    repeated_api_item_ids = 0
    for category, category_name, keyword in SEARCHES:
        print(f"Buscando mais vendidos: {keyword} (ordenação por quantidade vendida)")
        try:
            nodes = fetch_keyword(app_id, secret, keyword)
            report["searches"].append({
                "keyword": keyword,
                "category": category_name,
                "returned": len(nodes),
                "sort": "sales_desc",
                "status": "ok",
            })
            for item in nodes:
                api_result_rows += 1
                item_id = str(item.get("itemId") or "")
                if item_id:
                    if item_id in api_item_ids_seen:
                        repeated_api_item_ids += 1
                    else:
                        api_item_ids_seen.add(item_id)
                name = str(item.get("productName") or "").strip()
                link = str(item.get("offerLink") or "").strip()
                image = str(item.get("imageUrl") or "").strip()
                product_link = str(item.get("productLink") or "").strip()
                link_key = normalize_url(link)
                product_link_key = normalize_url(product_link)
                price = price_for(item)
                sales = int(to_number(item.get("sales")))
                rating = to_number(item.get("ratingStar"))
                commission = to_number(item.get("commissionRate"))

                if not name or not item_id or not affiliate_link_is_valid(link):
                    report["rejected"]["invalid_affiliate_or_name"] = report["rejected"].get("invalid_affiliate_or_name", 0) + 1
                    continue
                if not image_is_valid(image) or not price:
                    report["rejected"]["missing_image_or_price"] = report["rejected"].get("missing_image_or_price", 0) + 1
                    continue
                if sales < MIN_SALES:
                    report["rejected"]["not_enough_sales"] = report["rejected"].get("not_enough_sales", 0) + 1
                    continue
                if rating < MIN_RATING:
                    report["rejected"]["rating_below_4_5_or_missing"] = report["rejected"].get("rating_below_4_5_or_missing", 0) + 1
                    continue
                if commission < MIN_COMMISSION:
                    report["rejected"]["no_affiliate_commission"] = report["rejected"].get("no_affiliate_commission", 0) + 1
                    continue
                # A repeated API result for the same item should not create a second candidate.
                if item_id in candidates:
                    report["rejected"]["duplicate_api_result"] = report["rejected"].get("duplicate_api_result", 0) + 1
                    continue

                duplicate_reason = first_duplicate_reason(
                    item_id=item_id,
                    affiliate_link_key=link_key,
                    product_link_key=product_link_key,
                    name=name,
                    image=image,
                    existing_ids=all_ids,
                    existing_links=all_links,
                    candidate_links=candidate_links,
                    existing_product_links=all_product_links,
                    candidate_product_links=candidate_product_links,
                    existing_names=all_names,
                    candidate_names=candidate_names,
                    existing_image_names=all_image_names,
                    candidate_image_names=candidate_image_names,
                )
                if duplicate_reason:
                    report["rejected"]["duplicate"] = report["rejected"].get("duplicate", 0) + 1
                    report["duplicateReasons"][duplicate_reason] = (
                        report["duplicateReasons"].get(duplicate_reason, 0) + 1
                    )
                    continue

                resolved_category = classify_product_category(name, category)
                resolved_category_name = (
                    "Beleza & Skincare" if resolved_category == "beauty" else category_name
                )
                candidate = {
                    "itemId": item_id,
                    "name": name,
                    "productLink": product_link,
                    "affiliateUrl": link,
                    "image": image,
                    "price": price,
                    "sales": sales,
                    "ratingStar": rating,
                    "commissionRate": commission,
                    "shopId": str(item.get("shopId") or ""),
                    "shopName": str(item.get("shopName") or ""),
                    "category": resolved_category,
                    "categoryName": resolved_category_name,
                    "keyword": keyword,
                }
                candidates[item_id] = candidate
                candidate_names.append(name)
                candidate_links.add(link_key)
                if product_link_key:
                    candidate_product_links.add(product_link_key)
                image_key = normalize_url(image)
                if image_key:
                    candidate_image_names.setdefault(image_key, []).append(name)
        except Exception as exc:
            search_errors += 1
            report["searches"].append({
                "keyword": keyword,
                "category": category_name,
                "status": "error",
                "error": str(exc)[:400],
            })
            print(f"  Erro nesta busca; as outras categorias continuarão: {exc}")
            if "HTTP 401" in str(exc) or "HTTP 403" in str(exc) or "signature" in str(exc).lower():
                raise
        time.sleep(REQUEST_PAUSE)

    max_sales = max((item["sales"] for item in candidates.values()), default=0)
    max_commission = max((item["commissionRate"] for item in candidates.values()), default=0.0)
    for candidate in candidates.values():
        sales_score = 100.0 * math.log1p(candidate["sales"]) / math.log1p(max_sales) if max_sales > 0 else 0.0
        rating_score = min(100.0, max(0.0, candidate["ratingStar"] * 20.0))
        commission_score = min(100.0, 100.0 * candidate["commissionRate"] / max_commission) if max_commission > 0 else 0.0
        candidate["growthScore"] = round(
            0.55 * sales_score + 0.30 * rating_score + 0.15 * commission_score, 2
        )
    ranked = sorted(
        candidates.values(),
        key=lambda x: (x["growthScore"], x["sales"], x["ratingStar"]),
        reverse=True,
    )
    selected = []
    selected_names = []
    duplicate_candidates = 0
    for candidate in ranked:
        if is_duplicate_selected(candidate["name"], selected_names):
            duplicate_candidates += 1
            continue
        selected.append(candidate)
        selected_names.append(candidate["name"])
        if len(selected) >= run_target:
            break

    report["duplicateCandidatesRemoved"] = duplicate_candidates
    for candidate in selected:
        new_product = {
            "id": f"shopee-{candidate['itemId']}",
            "itemId": candidate["itemId"],
            "store": "Shopee",
            "name": candidate["name"],
            "category": candidate["category"],
            "categoryName": candidate["categoryName"],
            "description": (
                f"Mais vendido na Shopee: {candidate['sales']} vendas registradas. "
                f"Avaliação {candidate['ratingStar']:.1f}/5 na loja {candidate['shopName']}."
            ),
            "price": candidate["price"],
            "image": candidate["image"],
            "affiliateUrl": candidate["affiliateUrl"],
            "tag": "SHOPEE • MAIS VENDIDO",
            "icon": "🏆",
            "sales": candidate["sales"],
            "ratingStar": candidate["ratingStar"],
            "growthScore": candidate["growthScore"],
            "commissionRate": candidate["commissionRate"],
            "shopName": candidate["shopName"],
            "productLink": candidate["productLink"],
            "addedAt": today,
        }
        feed["products"].append(new_product)
        report["selected"].append({
            "itemId": candidate["itemId"],
            "name": candidate["name"],
            "sales": candidate["sales"],
            "ratingStar": candidate["ratingStar"],
            "commissionRate": candidate["commissionRate"],
            "growthScore": candidate["growthScore"],
            "category": candidate["categoryName"],
        })
        all_names.append(candidate["name"])
        all_links.add(normalize_url(candidate["affiliateUrl"]))
        all_ids.add(candidate["itemId"])
        product_link_key = normalize_url(candidate.get("productLink"))
        if product_link_key:
            all_product_links.add(product_link_key)
        image_key = normalize_url(candidate.get("image"))
        if image_key:
            all_image_names.setdefault(image_key, []).append(candidate["name"])

    report["added"] = len(selected)
    report["searchErrors"] = search_errors
    report["apiResultRows"] = api_result_rows
    report["apiUniqueItemIds"] = len(api_item_ids_seen)
    report["repeatedApiItemIds"] = repeated_api_item_ids
    report["candidatePool"] = len(ranked)
    report["rankingModel"] = "55% vendas normalizadas por log + 30% avaliação + 15% comissão relativa ao lote"
    report["minimums"] = {
        "sales": MIN_SALES,
        "rating": MIN_RATING,
        "commissionRate": MIN_COMMISSION,
        "requiredImage": True,
        "requiredAffiliateLink": True,
    }
    report["updatedAt"] = datetime.now(ZoneInfo("America/Sao_Paulo")).isoformat()

    # Mark the day only if enough searches succeeded to make a meaningful decision.
    successful_searches = sum(1 for item in report["searches"] if item.get("status") == "ok")
    required_successful_searches = max(5, math.ceil(len(SEARCHES) * 0.6))
    if successful_searches >= required_successful_searches:
        if today not in feed["dailyBatches"]:
            feed["dailyBatches"].append(today)
        feed["dailyBatches"] = feed["dailyBatches"][-90:]
        feed["lastValidatedAt"] = report["updatedAt"]
        feed["lastDailyAdded"] = already_added_today + len(selected)
        feed["selectionRule"] = (
            f"Top {DAILY_TARGET} by sales (sortType=2), rating >= 4.5, positive commission, "
            "valid affiliate link, valid image, valid price and no duplicates."
        )
    else:
        print(f"Somente {successful_searches}/{len(SEARCHES)} buscas responderam; são necessárias {required_successful_searches}. A data não será marcada como processada para permitir uma nova tentativa automática.")

    FEED_FILE.write_text(json.dumps(feed, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    REPORT_FILE.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    feed_changed = bool(selected)
    set_output("products_added", str(len(selected)))
    set_output("feed_changed", "true" if feed_changed else "false")

    print("========================================")
    print(f"Produtos novos adicionados nesta execução: {len(selected)} de {run_target} restantes; total do dia: {already_added_today + len(selected)}/{DAILY_TARGET}")
    print(f"Pool aprovado antes do corte diário: {len(ranked)}")
    print(f"Buscas com erro: {search_errors}")
    print("Critérios: vendidos, avaliação mínima 4,5, comissão positiva, foto, preço e link afiliado.")
    for index, item in enumerate(selected, 1):
        print(f"{index:02d}. {item['name']} | vendas={item['sales']} | nota={item['ratingStar']:.1f} | {item['price']}")
    if len(selected) < run_target:
        print(f"Atenção: apenas {len(selected)} dos {run_target} restantes passaram em todos os critérios. Total do dia: {already_added_today + len(selected)}/{DAILY_TARGET}. Não foram incluídos produtos fracos para completar a meta.")


if __name__ == "__main__":
    main()
