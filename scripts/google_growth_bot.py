#!/usr/bin/env python3
"""Google-only growth intelligence report for Vitrine Certeira.

Ranks real affiliate catalog items, audits technical SEO signals and writes
an auditable report. It does not claim affiliate sales from click data.
"""
from __future__ import annotations

import json
import math
import os
import re
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
FEED_FILE = ROOT / "data" / "shopee-products.json"
REPORT_FILE = ROOT / "data" / "google-growth-report.json"
SITEMAP_FILE = ROOT / "sitemap.xml"
HOME_FILE = ROOT / "index.html"
BASE_URL = "https://vitrinecerteira.com.br"

def number(value: object) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0

def is_https(value: object) -> bool:
    try:
        parsed = urlparse(str(value or "").strip())
        return parsed.scheme == "https" and bool(parsed.netloc)
    except Exception:
        return False

def growth_score(product: dict, max_sales: float, max_commission: float) -> float:
    sales = max(0.0, number(product.get("sales")))
    rating = min(5.0, max(0.0, number(product.get("ratingStar"))))
    commission = max(0.0, number(product.get("commissionRate")))
    sales_score = 100.0 * math.log1p(sales) / math.log1p(max_sales) if max_sales > 0 else 0.0
    rating_score = rating * 20.0
    commission_score = min(100.0, 100.0 * commission / max_commission) if max_commission > 0 else 0.0
    return round(0.55 * sales_score + 0.30 * rating_score + 0.15 * commission_score, 2)

def main() -> int:
    if not FEED_FILE.is_file():
        raise SystemExit("Feed de produtos ausente: data/shopee-products.json")
    feed = json.loads(FEED_FILE.read_text(encoding="utf-8"))
    products = feed.get("products")
    if not isinstance(products, list):
        raise SystemExit("Feed inválido: 'products' precisa ser uma lista.")

    valid = []
    issue_counts: Counter[str] = Counter()
    category_counts: Counter[str] = Counter()
    for raw in products:
        if not isinstance(raw, dict):
            issue_counts["registro_invalido"] += 1
            continue
        name = str(raw.get("name") or "").strip()
        image = str(raw.get("image") or "").strip()
        link = str(raw.get("affiliateUrl") or "").strip()
        price = str(raw.get("price") or "").strip()
        if not name:
            issue_counts["sem_nome"] += 1
        if not is_https(image):
            issue_counts["imagem_invalida_ou_ausente"] += 1
        if not is_https(link):
            issue_counts["link_afiliado_invalido_ou_ausente"] += 1
        if not price:
            issue_counts["preco_ausente"] += 1
        if number(raw.get("sales")) < 100:
            issue_counts["vendas_abaixo_de_100_ou_nao_informadas"] += 1
        if number(raw.get("ratingStar")) < 4.5:
            issue_counts["nota_abaixo_de_4_5_ou_nao_informada"] += 1
        if number(raw.get("commissionRate")) <= 0:
            issue_counts["comissao_ausente_ou_zero"] += 1
        if name and is_https(image) and is_https(link) and price:
            valid.append(raw)
            category_counts[str(raw.get("categoryName") or raw.get("category") or "Sem categoria")] += 1

    max_sales = max((number(p.get("sales")) for p in valid), default=0.0)
    max_commission = max((number(p.get("commissionRate")) for p in valid), default=0.0)
    ranked = []
    for p in valid:
        sales = number(p.get("sales"))
        rating = number(p.get("ratingStar"))
        commission = number(p.get("commissionRate"))
        if sales >= 100 and rating >= 4.5 and commission > 0:
            ranked.append({
                "id": str(p.get("itemId") or p.get("id") or ""),
                "name": str(p.get("name") or ""),
                "category": str(p.get("categoryName") or p.get("category") or ""),
                "price": str(p.get("price") or ""),
                "sales": int(sales),
                "rating": round(rating, 2),
                "growth_score": growth_score(p, max_sales, max_commission),
                "affiliate_link_valid": is_https(p.get("affiliateUrl")),
                "image_valid": is_https(p.get("image")),
            })
    ranked.sort(key=lambda p: (p["growth_score"], p["sales"], p["rating"]), reverse=True)

    sitemap_urls = []
    sitemap_status = "missing"
    if SITEMAP_FILE.is_file():
        try:
            tree = ET.parse(SITEMAP_FILE)
            sitemap_urls = [
                (node.text or "").strip()
                for node in tree.findall(".//{*}loc")
                if (node.text or "").strip()
            ]
            sitemap_status = "valid" if sitemap_urls else "empty"
        except ET.ParseError:
            sitemap_status = "invalid_xml"

    home = HOME_FILE.read_text(encoding="utf-8", errors="replace") if HOME_FILE.is_file() else ""
    measurement_ids = sorted(set(re.findall(r"gtag/js\?id=(G-[A-Z0-9]+)", home)))
    affiliate_event_installed = "affiliate_click" in home and 'rel~="sponsored"' in home
    ga_status = "configured" if measurement_ids and affiliate_event_installed else "incomplete"

    report = {
        "generated_at": datetime.now(ZoneInfo("America/Sao_Paulo")).isoformat(),
        "site": BASE_URL,
        "promotion_channel": "Google orgânico (SEO)",
        "social_networks": "disabled_by_project_scope",
        "catalog": {
            "total_records": len(products),
            "valid_cards_with_image_price_and_affiliate_link": len(valid),
            "products_meeting_sales_rating_and_commission_rules": len(ranked),
            "products_eligible_for_public_listing": len(ranked),
            "products_excluded_from_public_listing": len(products) - len(ranked),
            "public_listing_rules": {
                "minimum_sales": 100,
                "minimum_rating": 4.5,
                "commission": "positive",
                "price": "required",
                "image_and_affiliate_link": "valid_https"
            },
            "category_counts": dict(sorted(category_counts.items())),
            "quality_issues": dict(sorted(issue_counts.items())),
        },
        "commercial_intelligence": {
            "ranking_model": "55% vendas normalizadas por log + 30% avaliação + 15% comissão relativa ao lote",
            "top_products": ranked[:50],
        },
        "google_presence": {
            "sitemap_status": sitemap_status,
            "sitemap_url_count": len(sitemap_urls),
            "sitemap_homepage_included": BASE_URL + "/" in sitemap_urls,
            "robots_txt_present": (ROOT / "robots.txt").is_file(),
            "ga4_measurement_ids_detected": measurement_ids,
            "affiliate_click_event_installed": affiliate_event_installed,
            "ga4_status": ga_status,
            "search_console_data_imported_by_this_bot": False,
        },
        "measurement_limits": {
            "affiliate_clicks": "O código do site envia o evento affiliate_click ao GA4.",
            "confirmed_orders": "Não são inferidos a partir de cliques. Precisam de relatório de pedidos da rede afiliada.",
            "confirmed_commissions": "Não disponíveis neste feed de ofertas; não são estimadas como receita realizada.",
        },
        "next_actions": [
            "Acompanhar indexação, consultas e páginas no Google Search Console.",
            "Comparar cliques affiliate_click com pedidos e comissões confirmados no painel da rede afiliada.",
            "Atualizar conteúdos editoriais úteis; não criar páginas em massa apenas para palavras-chave.",
        ],
    }

    REPORT_FILE.parent.mkdir(parents=True, exist_ok=True)
    REPORT_FILE.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    summary = [
        "## Vitrine Certeira — Google Growth Bot",
        f"- Catálogo: **{len(products)}** registros.",
        f"- Cards com nome, preço, imagem e link válido: **{len(valid)}**.",
        f"- Produtos elegíveis para exibição (vendas >=100, nota >=4,5 e comissão positiva): **{len(ranked)}**.",
        f"- Produtos excluídos dos cards por critérios comerciais: **{len(products) - len(ranked)}**.",
        f"- URLs no sitemap: **{len(sitemap_urls)}** ({sitemap_status}).",
        f"- GA4: **{ga_status}**; evento affiliate_click instalado: **{affiliate_event_installed}**.",
        "- Canal de divulgação configurado: **Google orgânico**; redes sociais não são usadas.",
        "- Pedidos e comissões confirmados: **não inferidos por cliques**.",
    ]
    print("\n".join(summary))
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as out:
            out.write("\n".join(summary) + "\n")
            out.write("\n### Produtos prioritários (pontuação comercial)\n")
            for item in ranked[:10]:
                out.write(f"- {item['name']} — score {item['growth_score']}, vendas {item['sales']}, nota {item['rating']:.1f}\n")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
