#!/usr/bin/env python3
"""Generate editorial landing pages for the 20 strongest eligible affiliate products."""
from __future__ import annotations

import html
import json
import re
import unicodedata
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
from analytics_tracking import analytics_tracking_script
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
FEED = ROOT / "data" / "shopee-products.json"
OUT = ROOT / "produtos"
SITEMAP = ROOT / "sitemap.xml"
PINTEREST_STATE = ROOT / "data" / "pinterest-rss-state.json"
BASE = "https://vitrinecerteira.com.br"
NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
ET.register_namespace("", NS["sm"])

CATEGORY = {
    "tech": "Tecnologia", "fitness": "Academia & Fitness", "casa": "Casa & Cozinha",
    "tools": "Ferramentas", "auto": "Automotivo", "agro": "Agro & Campo",
    "perfume": "Perfumes", "beauty": "Beleza & Skincare", "games": "Games & Acessórios",
    "util": "Utilidades",
}

def esc(value: object) -> str:
    return html.escape(str(value or ""), quote=True)

def slugify(value: str) -> str:
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    value = re.sub(r"[^a-zA-Z0-9]+", "-", value.lower()).strip("-")
    return value[:72].strip("-") or "produto"

def eligible(p: dict) -> bool:
    return (
        bool(str(p.get("name") or "").strip())
        and str(p.get("image") or "").startswith("https://")
        and str(p.get("affiliateUrl") or "").startswith("https://")
        and bool(str(p.get("price") or "").strip())
        and not re.search(r"consulte na loja", str(p.get("price") or ""), re.I)
        and float(p.get("sales") or 0) >= 100
        and float(p.get("ratingStar") or 0) >= 4.5
        and float(p.get("commissionRate") or 0) > 0
    )


PRODUCT_CHECKLISTS = {
    "tech": [
        "Confirme a compatibilidade com o modelo do aparelho e a versão do sistema que você utiliza.",
        "Compare conexão, potência, capacidade e recursos anunciados; confira quais acessórios acompanham o produto.",
        "Verifique dimensões, garantia, assistência e avaliações recentes de compradores.",
        "Para itens elétricos, confira tensão, potência e tipo de conector antes da compra.",
    ],
    "fitness": [
        "Confira dimensões, material, capacidade ou carga máxima informada pelo fabricante.",
        "Verifique estabilidade, acabamento, ajustes e espaço necessário para usar ou guardar o equipamento.",
        "Leia as instruções de montagem, conservação e uso seguro antes de iniciar o treino.",
        "Compare avaliações de compradores que utilizam o produto para a mesma modalidade.",
    ],
    "casa": [
        "Meça o espaço disponível e compare as dimensões externas e a capacidade do produto.",
        "Confira material, facilidade de limpeza e resistência adequada ao uso pretendido.",
        "Em aparelhos elétricos, confirme tensão, potência e requisitos de instalação.",
        "Compare quantidade por embalagem, garantia, frete e condições de devolução.",
    ],
    "tools": [
        "Confirme se o tipo de ferramenta e os acessórios atendem à tarefa e ao material do serviço.",
        "Compare alimentação elétrica ou bateria, potência, encaixes e disponibilidade de peças.",
        "Verifique dimensões, peso, garantia e instruções de manutenção do fabricante.",
        "Confira as orientações de proteção e uso seguro indicadas no manual.",
    ],
    "auto": [
        "Confirme compatibilidade com marca, modelo, ano e versão do veículo, quando aplicável.",
        "Verifique medidas, conectores e requisitos de instalação antes de comprar.",
        "Confira se a instalação exige profissional especializado e siga as especificações do fabricante.",
        "Compare materiais, garantia, avaliações recentes e política de devolução.",
    ],
    "agro": [
        "Considere ambiente, frequência de uso e exposição a poeira, umidade e sol.",
        "Compare capacidade, autonomia, dimensões e resistência informadas pelo fabricante.",
        "Verifique disponibilidade de peças, manutenção e assistência técnica.",
        "Para produtos de aplicação, siga o rótulo e as orientações técnicas do fabricante.",
    ],
    "perfume": [
        "Compare família olfativa, concentração, volume e notas descritas pelo fabricante.",
        "Considere o preço por mililitro ao comparar frascos e apresentações diferentes.",
        "Confira procedência, lacre, reputação do vendedor e avaliações recentes.",
        "Verifique se o anúncio informa claramente o conteúdo e a quantidade da embalagem.",
    ],
    "beauty": [
        "Leia a composição e os ativos informados pelo fabricante; não presuma resultados não comprovados no anúncio.",
        "Confira o tipo de pele indicado, o modo de uso e os alertas do fabricante.",
        "Compare volume, quantidade por embalagem e preço por unidade ou mililitro.",
        "Verifique procedência, vendedor, avaliações recentes e política de devolução.",
    ],
    "games": [
        "Confirme compatibilidade com PC, console ou dispositivo móvel e com a versão do sistema.",
        "Compare conexão, compatibilidade de software e recursos realmente necessários.",
        "Considere ergonomia, dimensões, autonomia e conforto para o tempo de uso previsto.",
        "Verifique garantia, acessórios incluídos e avaliações de compradores da mesma plataforma.",
    ],
    "util": [
        "Confira dimensões, material e capacidade para ter certeza de que o produto atende ao espaço e à tarefa.",
        "Verifique instruções de limpeza, conservação e limites de uso.",
        "Compare quantidade por embalagem e preço por unidade quando houver kits ou variações.",
        "Confira avaliações recentes, vendedor, frete, prazo e política de devolução.",
    ],
}


def product_checklist(category_key: str) -> list[str]:
    """Return conservative category-level checks without inventing product specs."""
    return list(PRODUCT_CHECKLISTS.get(str(category_key or ""), PRODUCT_CHECKLISTS["util"]))



def product_page(p: dict, slug: str, updated: str) -> str:
    name = str(p["name"]).strip()
    category = CATEGORY.get(str(p.get("category") or ""), "Achados")
    desc = str(p.get("description") or f"Confira as informações disponíveis para {name}.").strip()
    price = str(p.get("price") or "Consulte a loja")
    image = str(p["image"])
    link = str(p["affiliateUrl"])
    sales = int(float(p.get("sales") or 0))
    rating = float(p.get("ratingStar") or 0)
    store = str(p.get("shopName") or p.get("store") or "Loja parceira")
    canonical = f"{BASE}/produtos/{slug}/"
    checklist = "".join(f"<li>{esc(item)}</li>" for item in product_checklist(str(p.get("category") or "")))
    # A page about a product is not the seller's checkout page. Avoid Offer/availability
    # and aggregateRating markup: the affiliate site does not control checkout or reviews.
    schema = {
        "@context": "https://schema.org",
        "@type": "WebPage",
        "name": f"{name} | Vitrine Certeira",
        "description": f"{desc} Compare informações e confira as condições na loja parceira.",
        "url": canonical,
        "dateModified": updated,
        "about": {"@type": "Product", "name": name, "image": image, "description": desc},
        "isPartOf": {"@type": "WebSite", "name": "Vitrine Certeira", "url": BASE + "/"},
        "breadcrumb": {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Início", "item": BASE + "/"},
            {"@type": "ListItem", "position": 2, "name": "Produtos selecionados", "item": BASE + "/produtos/"},
            {"@type": "ListItem", "position": 3, "name": name, "item": canonical},
        ]},
    }
    schema_json = json.dumps(schema, ensure_ascii=False).replace("<", "\\u003c")
    return f'''<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="index,follow,max-image-preview:large">
<meta name="description" content="{esc((desc + ' Veja preço informado, avaliações e vendas da loja e confira a oferta na página oficial. ')[:155])}">
<link rel="canonical" href="{esc(canonical)}">
<meta property="og:type" content="website"><meta property="og:site_name" content="Vitrine Certeira">
<meta property="og:title" content="{esc(name)} | Vitrine Certeira">
<meta property="og:description" content="{esc(desc[:200])}"><meta property="og:image" content="{esc(image)}">
<title>{esc(name)} | Vitrine Certeira</title>
<script type="application/ld+json">{schema_json}</script>
{analytics_tracking_script("product_page")}
<style>
:root{{--bg:#0d0d0f;--panel:#19191d;--text:#f5f5f6;--muted:#b8b8c0;--accent:#ff921f;--border:#303037}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--text);font:16px/1.65 Inter,system-ui,-apple-system,"Segoe UI",sans-serif}}a{{color:inherit;text-decoration:none}}.wrap{{width:min(100% - 32px,1080px);margin:auto}}header{{border-bottom:1px solid var(--border);padding:18px 0}}.brand{{font-weight:900}}.brand span{{color:var(--accent)}}main{{padding:38px 0 60px}}.crumb{{font-size:13px;color:var(--muted);margin-bottom:25px}}.crumb a{{color:var(--accent)}}.layout{{display:grid;grid-template-columns:1fr 1fr;gap:34px;align-items:start}}.photo{{background:#18181b;border:1px solid var(--border);border-radius:20px;padding:18px}}.photo img{{width:100%;height:auto;max-height:520px;object-fit:contain;display:block;border-radius:12px}}.panel{{background:var(--panel);border:1px solid var(--border);border-radius:20px;padding:26px}}.eyebrow{{color:var(--accent);font-size:12px;font-weight:800;text-transform:uppercase;letter-spacing:1px}}h1{{font-size:clamp(27px,4vw,40px);line-height:1.18;margin:10px 0 14px}}.muted{{color:var(--muted)}}.facts{{display:grid;grid-template-columns:repeat(2,1fr);gap:10px;margin:22px 0}}.fact{{background:#111113;border:1px solid var(--border);border-radius:12px;padding:13px}}.fact b{{display:block;font-size:18px;color:var(--accent)}}.fact small{{color:var(--muted)}}.price{{font-size:27px;font-weight:900;margin:18px 0}}.cta{{display:block;text-align:center;background:var(--accent);color:#171717;padding:15px;border-radius:12px;font-weight:900}}.disclosure{{font-size:12px;color:var(--muted);margin-top:14px}}.section{{margin-top:34px;background:var(--panel);border:1px solid var(--border);border-radius:18px;padding:23px}}.checklist{{margin:0;padding-left:21px;color:var(--muted)}}.checklist li{{margin:8px 0}}h2{{font-size:21px;margin:0 0 10px}}footer{{border-top:1px solid var(--border);padding:24px 0;color:var(--muted);font-size:12px}}
@media(max-width:760px){{.layout{{grid-template-columns:1fr;gap:18px}}main{{padding-top:25px}}.panel{{padding:20px}}}}
</style></head>
<body><header><div class="wrap"><a class="brand" href="/">VITRINE <span>CERTEIRA</span></a></div></header>
<main class="wrap">
<nav class="crumb"><a href="/">Início</a> / <a href="/produtos/">Produtos selecionados</a> / {esc(category)}</nav>
<div class="layout"><div class="photo"><img src="{esc(image)}" alt="{esc(name)}" fetchpriority="high"></div>
<article class="panel" data-vc-product-id="{esc(str(p.get('itemId') or p.get('id') or slug))}" data-vc-product-name="{esc(name)}" data-vc-product-category="{esc(category)}" data-vc-product-sales="{sales}" data-vc-product-rating="{rating:.1f}"><div class="eyebrow">{esc(category)} • Oferta afiliada</div>
<h1>{esc(name)}</h1><p class="muted">{esc(desc)}</p>
<div class="facts"><div class="fact"><b>{sales:,}</b><small>Vendas informadas pela loja</small></div><div class="fact"><b>★ {rating:.1f}/5</b><small>Avaliação informada pela loja</small></div><div class="fact"><b>{esc(store)}</b><small>Loja parceira</small></div><div class="fact"><b>{updated}</b><small>Dados atualizados</small></div></div>
<div class="price">{esc(price)}</div>
<a class="cta" href="{esc(link)}" target="_blank" rel="nofollow sponsored noopener">Conferir preço e disponibilidade na loja ↗</a>
<p class="disclosure">Este conteúdo contém link de afiliado. A Vitrine Certeira poderá receber uma comissão se você comprar por este link, sem custo adicional para você. Preço, estoque, frete e condições podem mudar; confirme tudo na loja antes de comprar.</p>
</article></div>
<section class="section"><h2>O que conferir antes de comprar</h2><ul class="checklist">{checklist}</ul><p class="muted">Estes são critérios gerais para a categoria e não substituem a descrição técnica do anúncio. Confirme as especificações, variações disponíveis, prazo de entrega, garantia, reputação do vendedor e política de devolução na loja. As vendas, avaliações e preços exibidos são dados informados pela loja e podem mudar.</p></section>
</main><footer><div class="wrap">© {datetime.now().year} Vitrine Certeira • Curadoria de ofertas e comparação de informações.</div></footer></body></html>'''

def main() -> None:
    feed = json.loads(FEED.read_text(encoding="utf-8"))
    ranked = [p for p in feed.get("products", []) if eligible(p)]
    ranked.sort(key=lambda p: (float(p.get("growthScore") or 0), float(p.get("sales") or 0), float(p.get("ratingStar") or 0)), reverse=True)
    # Keep the 20 strongest SEO pages and generate pages for all eligible
    # products scheduled in today's Pinterest RSS batch.
    selected, seen = [], set()
    for p in ranked[:20]:
        key = str(p.get("itemId") or p.get("id") or p.get("affiliateUrl"))
        if key not in seen:
            seen.add(key)
            selected.append(p)

    pinterest_state = json.loads(PINTEREST_STATE.read_text(encoding="utf-8")) if PINTEREST_STATE.exists() else {}
    today = datetime.now(ZoneInfo("America/Sao_Paulo")).date().isoformat()
    scheduled_ids = set()
    # Every URL already exposed in the Pinterest RSS must resolve to a real
    # first-party product page, including historical items retained in the feed.
    for item in pinterest_state.get("items", []):
        if not isinstance(item, dict):
            continue
        product_id = str(item.get("productId") or "").strip()
        if not product_id:
            guid_parts = str(item.get("guid") or "").split("-", 5)
            if len(guid_parts) == 6:
                product_id = guid_parts[5]
        if product_id:
            scheduled_ids.add(product_id)
    products_by_id = {str(p.get("id") or ""): p for p in feed.get("products", []) if isinstance(p, dict)}
    for product_id in sorted(scheduled_ids):
        p = products_by_id.get(product_id)
        if not p or not eligible(p):
            continue
        key = str(p.get("itemId") or p.get("id") or p.get("affiliateUrl"))
        if key not in seen:
            seen.add(key)
            selected.append(p)
    if len(selected) < 10:
        raise RuntimeError(f"Apenas {len(selected)} produtos passaram pelos critérios; geração cancelada.")
    updated = datetime.now(timezone.utc).date().isoformat()
    OUT.mkdir(parents=True, exist_ok=True)
    cards = []
    urls = []
    for p in selected:
        slug = slugify(str(p["name"])) + "-" + slugify(str(p.get("itemId") or p.get("id") or ""))[-18:]
        folder = OUT / slug
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "index.html").write_text(product_page(p, slug, updated), encoding="utf-8")
        url = f"{BASE}/produtos/{slug}/"
        urls.append(url)
        cards.append(f'<article><a href="/produtos/{slug}/"><img src="{esc(p["image"])}" alt="{esc(p["name"])}" loading="lazy"><h2>{esc(p["name"])}</h2></a><p>{int(float(p.get("sales") or 0)):,} vendas informadas • ★ {float(p.get("ratingStar") or 0):.1f}/5</p><a class="button" href="/produtos/{slug}/">Ver análise e oferta</a></article>')

    # Older product pages may still be in the sitemap; retrofit the same click event
    # without inventing product IDs or removing URLs/redirect targets.
    for existing_page in OUT.glob("*/index.html"):
        page_html = existing_page.read_text(encoding="utf-8")
        if "G-ZRZ9ZCZJEH" in page_html and "affiliate_click" in page_html:
            continue
        if "</head>" not in page_html:
            raise RuntimeError(f"Página individual sem fechamento head: {existing_page}")
        page_html = page_html.replace(
            "</head>",
            analytics_tracking_script("product_page") + "\\n</head>",
            1,
        )
        existing_page.write_text(page_html, encoding="utf-8")

    index = f'''<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="index,follow"><meta name="description" content="Produtos selecionados pela Vitrine Certeira com base em vendas, avaliações, preço, imagem e link de afiliado."><link rel="canonical" href="{BASE}/produtos/"><title>Produtos selecionados | Vitrine Certeira</title><style>body{{margin:0;background:#0d0d0f;color:#f5f5f6;font:16px/1.5 system-ui}}main{{max-width:1180px;margin:auto;padding:30px 18px}}a{{color:inherit;text-decoration:none}}h1{{font-size:36px}}p{{color:#aaa}}.grid{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px}}article{{background:#19191d;border:1px solid #303037;border-radius:16px;padding:14px}}img{{width:100%;height:190px;object-fit:contain;background:#111;border-radius:10px}}h2{{font-size:16px;line-height:1.4}}.button{{display:block;background:#ff921f;color:#171717;text-align:center;padding:10px;border-radius:10px;font-weight:800}}@media(max-width:800px){{.grid{{grid-template-columns:repeat(2,minmax(0,1fr))}}}}@media(max-width:420px){{.grid{{grid-template-columns:1fr}}}}</style></head><body><main><a href="/">← Vitrine Certeira</a><h1>Produtos selecionados</h1><p>Seleção atualizada com critérios de vendas, avaliação, comissão, imagem e link de afiliado. Confira os detalhes e as condições diretamente na loja.</p><div class="grid">{''.join(cards)}</div></main></body></html>'''
    (OUT / "index.html").write_text(index, encoding="utf-8")
    tree = ET.parse(SITEMAP)
    root = tree.getroot()
    existing = {el.find("sm:loc", NS).text: el for el in root.findall("sm:url", NS) if el.find("sm:loc", NS) is not None}
    for url in [f"{BASE}/produtos/"] + urls:
        element = existing.get(url)
        if element is None:
            element = ET.SubElement(root, f"{{{NS['sm']}}}url")
            ET.SubElement(element, f"{{{NS['sm']}}}loc").text = url
        lastmod = element.find("sm:lastmod", NS)
        if lastmod is None: lastmod = ET.SubElement(element, f"{{{NS['sm']}}}lastmod")
        lastmod.text = updated
        priority = element.find("sm:priority", NS)
        if priority is None: priority = ET.SubElement(element, f"{{{NS['sm']}}}priority")
        priority.text = "0.75" if url.endswith("/produtos/") else "0.65"
    ET.indent(tree, space="  ")
    tree.write(SITEMAP, encoding="utf-8", xml_declaration=True)
    print(f"Geradas {len(selected)} páginas individuais e catálogo. Sitemap atualizado.")

if __name__ == "__main__":
    main()
