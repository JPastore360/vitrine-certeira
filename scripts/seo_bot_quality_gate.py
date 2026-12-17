#!/usr/bin/env python3
"""Read-only quality gate for the Vitrine Certeira static catalog and SEO pages.

Runs after build_catalog_pages.py and before the catalog commit. It never edits
site files; any failed check stops the publishing workflow.
"""
from __future__ import annotations

import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parents[1]
BASE_URL = "https://vitrinecerteira.com.br"
FEED_FILE = ROOT / "data" / "shopee-products.json"
REPORT_FILE = ROOT / "data" / "shopee-bestsellers-report.json"
GROWTH_REPORT_FILE = ROOT / "data" / "google-growth-report.json"
SITEMAP_FILE = ROOT / "sitemap.xml"
ROBOTS_FILE = ROOT / "robots.txt"
HOME_FILE = ROOT / "index.html"

COMMERCIAL_GUIDE_SLUGS = [
    "tira-manchas-e-limpeza",
    "fones-bluetooth",
    "organizadores-para-casa",
    "cuidados-automotivos",
    "ventiladores-para-casa",
]


CATEGORY_SLUGS = {
    "tech": "tecnologia",
    "fitness": "academia-fitness",
    "casa": "casa-cozinha",
    "tools": "ferramentas",
    "auto": "automotivo",
    "agro": "agro-campo",
    "perfume": "perfumes-cuidados",
    "beauty": "beleza-skincare",
    "games": "games",
    "util": "utilidades",
}


class PageMetadata(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title = ""
        self._in_title = False
        self.description = ""
        self.canonical = ""
        self.robots = ""
        self.h1_count = 0
        self.sponsored_links = 0
        self.json_ld_count = 0
        self._in_json_ld = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        data = {key.lower(): value or "" for key, value in attrs}
        tag = tag.lower()
        if tag == "title":
            self._in_title = True
        elif tag == "meta":
            name = data.get("name", "").lower()
            if name == "description":
                self.description = data.get("content", "").strip()
            elif name == "robots":
                self.robots = data.get("content", "").strip().lower()
        elif tag == "link" and "canonical" in data.get("rel", "").lower().split():
            self.canonical = data.get("href", "").strip()
        elif tag == "h1":
            self.h1_count += 1
        elif tag == "a" and "sponsored" in data.get("rel", "").lower().split():
            self.sponsored_links += 1
        elif tag == "script" and data.get("type", "").lower() == "application/ld+json":
            self.json_ld_count += 1
            self._in_json_ld = True

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "title":
            self._in_title = False
        elif tag == "script":
            self._in_json_ld = False

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title += data


def add_error(errors: list[str], message: str) -> None:
    errors.append(message)


def inspect_page(path: Path, expected_url: str, errors: list[str], is_category: bool) -> dict:
    if not path.is_file():
        add_error(errors, f"Página ausente no repositório: {path.relative_to(ROOT)}")
        return {}

    source = path.read_text(encoding="utf-8", errors="replace")
    parser = PageMetadata()
    parser.feed(source)

    if not parser.title.strip():
        add_error(errors, f"Título ausente: {path.relative_to(ROOT)}")
    if not parser.description:
        add_error(errors, f"Meta description ausente: {path.relative_to(ROOT)}")
    if parser.canonical.rstrip("/") != expected_url.rstrip("/"):
        add_error(errors, f"Canonical ausente ou divergente: {path.relative_to(ROOT)}")
    if "noindex" in parser.robots:
        add_error(errors, f"Página marcada como noindex: {path.relative_to(ROOT)}")
    if parser.h1_count == 0:
        add_error(errors, f"H1 ausente: {path.relative_to(ROOT)}")
    if is_category:
        if parser.json_ld_count == 0:
            add_error(errors, f"Dados estruturados ausentes: {path.relative_to(ROOT)}")
        if parser.sponsored_links == 0:
            add_error(errors, f"Nenhum link de afiliado renderizado: {path.relative_to(ROOT)}")

    return {
        "path": str(path.relative_to(ROOT)),
        "title": parser.title.strip(),
        "canonical": parser.canonical,
        "h1_count": parser.h1_count,
        "sponsored_links": parser.sponsored_links,
        "json_ld_count": parser.json_ld_count,
    }


def main() -> int:
    errors: list[str] = []
    warnings: list[str] = []

    for required in (FEED_FILE, REPORT_FILE, GROWTH_REPORT_FILE, SITEMAP_FILE, ROBOTS_FILE, HOME_FILE):
        if not required.is_file():
            add_error(errors, f"Arquivo obrigatório ausente: {required.relative_to(ROOT)}")

    if errors:
        print("\n".join(f"ERRO: {item}" for item in errors))
        return 1

    feed = json.loads(FEED_FILE.read_text(encoding="utf-8"))
    products = feed.get("products")
    if not isinstance(products, list):
        add_error(errors, "O feed Shopee não contém uma lista 'products'.")
        products = []

    try:
        growth_report = json.loads(GROWTH_REPORT_FILE.read_text(encoding="utf-8"))
        if growth_report.get("promotion_channel") != "Google orgânico (SEO)":
            add_error(errors, "O relatório Growth Bot não está configurado para Google orgânico.")
        if growth_report.get("catalog", {}).get("total_records") != len(products):
            add_error(errors, "O relatório Growth Bot está desatualizado em relação ao feed.")
        if growth_report.get("google_presence", {}).get("sitemap_status") != "valid":
            add_error(errors, "O Growth Bot não confirmou um sitemap XML válido.")
    except Exception as exc:
        add_error(errors, f"Relatório Google Growth Bot ausente ou inválido: {exc}")

    seen_links: set[str] = set()
    seen_ids: set[str] = set()
    category_counts: dict[str, int] = {}
    for index, product in enumerate(products, start=1):
        prefix = f"Produto #{index}"
        if not isinstance(product, dict):
            add_error(errors, f"{prefix}: registro não é um objeto JSON.")
            continue

        for field in ("name", "price", "category", "image", "affiliateUrl"):
            if not str(product.get(field) or "").strip():
                add_error(errors, f"{prefix}: campo obrigatório ausente: {field}.")

        affiliate = urlparse(str(product.get("affiliateUrl") or ""))
        image = urlparse(str(product.get("image") or ""))
        if affiliate.scheme != "https" or not affiliate.hostname:
            add_error(errors, f"{prefix}: link de afiliado não é HTTPS válido.")
        if image.scheme != "https" or not image.hostname:
            add_error(errors, f"{prefix}: imagem não é HTTPS válida.")

        link = str(product.get("affiliateUrl") or "").strip().rstrip("/")
        if link:
            if link in seen_links:
                add_error(errors, f"{prefix}: link de afiliado duplicado.")
            seen_links.add(link)

        item_id = str(product.get("itemId") or product.get("id") or "").strip()
        if item_id:
            if item_id in seen_ids:
                add_error(errors, f"{prefix}: identificador duplicado: {item_id}.")
            seen_ids.add(item_id)

        category = str(product.get("category") or "").strip()
        if category and category not in CATEGORY_SLUGS:
            add_error(errors, f"{prefix}: categoria sem página mapeada: {category}.")
        elif category:
            category_counts[category] = category_counts.get(category, 0) + 1

    try:
        sitemap = ET.parse(SITEMAP_FILE)
        locs = [
            (element.text or "").strip()
            for element in sitemap.findall(".//{*}loc")
            if (element.text or "").strip()
        ]
    except Exception as exc:
        add_error(errors, f"Sitemap XML inválido: {exc}")
        locs = []

    if not locs:
        add_error(errors, "Sitemap sem URLs.")
    if len(locs) != len(set(locs)):
        add_error(errors, "Sitemap contém URLs duplicadas.")
    if BASE_URL + "/" not in locs:
        add_error(errors, "A página inicial não está no sitemap.")

    sitemap_paths: set[str] = set()
    for url in locs:
        parsed = urlparse(url)
        if parsed.scheme != "https" or parsed.netloc.lower() != "vitrinecerteira.com.br":
            add_error(errors, f"URL fora do domínio canônico no sitemap: {url}")
            continue
        decoded = unquote(parsed.path)
        parts = [part for part in decoded.split("/") if part]
        if any(part in (".", "..") for part in parts):
            add_error(errors, f"Caminho inseguro no sitemap: {url}")
            continue
        relative = "/".join(parts)
        target = ROOT / relative if relative else HOME_FILE
        if target.is_dir():
            target = target / "index.html"
        if not target.is_file():
            add_error(errors, f"URL do sitemap sem arquivo correspondente: {url}")
            continue
        sitemap_paths.add(parsed.path)

    robots = ROBOTS_FILE.read_text(encoding="utf-8", errors="replace")
    if "Sitemap: " + BASE_URL + "/sitemap.xml" not in robots:
        add_error(errors, "robots.txt não aponta para o sitemap canônico.")
    if not re.search(r"(?im)^Allow:\s*/\s*$", robots):
        warnings.append("robots.txt não contém uma regra explícita Allow: /.")

    home_metadata = inspect_page(HOME_FILE, BASE_URL + "/", errors, False)
    category_pages = []
    for category, slug in CATEGORY_SLUGS.items():
        if category not in category_counts:
            continue
        url = f"{BASE_URL}/achados/{slug}/"
        if f"/achados/{slug}/" not in sitemap_paths:
            add_error(errors, f"Categoria com produtos fora do sitemap: {url}")
        page_path = ROOT / "achados" / slug / "index.html"
        category_pages.append(inspect_page(page_path, url, errors, True))

    commercial_guide_pages = []
    for slug in COMMERCIAL_GUIDE_SLUGS:
        guide_url = f"{BASE_URL}/guias/{slug}/"
        if f"/guias/{slug}/" not in sitemap_paths:
            add_error(errors, f"Guia comercial fora do sitemap: {guide_url}")
        guide_path = ROOT / "guias" / slug / "index.html"
        metadata = inspect_page(guide_path, guide_url, errors, True)
        if metadata and metadata.get("sponsored_links", 0) < 1:
            add_error(errors, f"Guia comercial sem produtos afiliados: {guide_url}")
        commercial_guide_pages.append(metadata)

    report = {
        "status": "failed" if errors else "passed",
        "feed_products": len(products),
        "unique_affiliate_links": len(seen_links),
        "sitemap_urls": len(locs),
        "category_pages_checked": len(category_pages),
        "commercial_guide_pages_checked": len(commercial_guide_pages),
        "category_product_counts": {
            CATEGORY_SLUGS[key]: count for key, count in sorted(category_counts.items())
        },
        "home": home_metadata,
        "errors": errors,
        "warnings": warnings,
    }

    output = json.dumps(report, ensure_ascii=False, indent=2)
    print(output)

    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as summary:
            summary.write("## Vitrine Certeira — SEO quality gate\n\n")
            summary.write(f"- Resultado: **{report['status']}**\n")
            summary.write(f"- Produtos verificados: **{len(products)}**\n")
            summary.write(f"- URLs no sitemap: **{len(locs)}**\n")
            summary.write(f"- Categorias verificadas: **{len(category_pages)}**\n")
            for warning in warnings:
                summary.write(f"- Aviso: {warning}\n")
            for error in errors:
                summary.write(f"- ERRO: {error}\n")

    if errors:
        for item in errors:
            print(f"ERRO: {item}", file=sys.stderr)
        return 1
    for item in warnings:
        print(f"AVISO: {item}")
    print("SEO quality gate aprovado. Nenhum arquivo do site foi alterado por esta auditoria.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
