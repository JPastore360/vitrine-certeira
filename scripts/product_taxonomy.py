"""Shared, conservative taxonomy for the Vitrine Certeira product catalog.

Classification uses product titles, prioritizes specific intent and preserves the
current category when a title does not provide enough evidence.
"""
from __future__ import annotations

import re
import unicodedata


def _normalize(value: object) -> str:
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = "".join(char for char in text if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


# High-confidence title signals only. Generic words such as "suporte", "kit",
# "fitness" in a smartwatch title, or "perfume" in a car freshener are not enough.
_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("games", (
        r"\b(?:playstation|ps[345]|xbox|nintendo|switch|gamepad|controle gamer|"
        r"headset gamer|mouse gamer|teclado gamer|cadeira gamer|console gamer|"
        r"jogo para pc|jogos para pc)\b",
    )),
    ("auto", (
        r"\b(?:automotivo|automotiva|acessorio automotivo|carro|veicular|"
        r"motocicleta|moto|capacete|pneu|retrovisor|scanner automotivo|"
        r"tapete automotivo|som automotivo|limpeza automotiva|"
        r"suporte.{0,25}(?:moto|motocicleta|painel do carro)|"
        r"(?:moto|motocicleta).{0,25}suporte.{0,20}(?:celular|telefone|gps)|"
        r"carregador de bateria.{0,20}(?:carro|moto)|"
        r"aromatizador de carro|perfume automotivo)\b",
    )),
    ("fitness", (
        r"\b(?:academia|musculacao|halteres?|anilhas?|kettlebell|"
        r"faixa elastica.{0,20}(?:treino|exercicio)|elastico.{0,20}(?:treino|academia)|"
        r"colchonete.{0,20}(?:academia|exercicio|yoga|pilates)|"
        r"tapete.{0,20}(?:yoga|pilates|exercicio)|corda de pular|pular corda|"
        r"banco supino|barra fixa|luva.{0,15}(?:academia|treino)|"
        r"acessorios fitness|equipamento de treino|kit academia|"
        r"rolo de liberação miofascial|rolo miofascial)\b",
    )),
    ("agro", (
        r"\b(?:rocadeira|motosserra|pulverizador.{0,25}(?:agricola|manual|costal)|"
        r"irrigacao|jardinagem|mangueira de jardim|ferramentas? de jardim|ferramentas? de jardinagem|"
        r"poda de galhos|podador de galhos|horta|plantio|agricola|agricultura|"
        r"ordenha|rural|fazenda|soprador de folhas)\b",
    )),
    ("tools", (
        r"\b(?:furadeira|parafusadeira|lixadeira|esmerilhadeira|"
        r"jogo de chaves|chave de impacto|alicate|broca|serra eletrica|"
        r"serrote|ferramentas eletricas|kit ferramentas|ferramenta profissional|"
        r"pistola de pintura|pulverizador de tinta|compressor de pintura)\b",
    )),
    ("beauty", (
        r"\b(?:skincare|skin care|serum|protetor solar|hidratante facial|"
        r"hidratante labial|hidratante corporal|creme hidratante|creme facial|creme para olhos|"
        r"gel de limpeza facial|mascara facial|oleo labial|retinol|retinal|"
        r"niacinamida|ampoule|centella|maquiagem|batom|base facial|corretivo|"
        r"esponja de maquiagem|manicure|pedicure|lixa de unha|esmalte|"
        r"cuidados com a pele|renovadores faciais|cosmetico)\b",
    )),
    ("perfume", (
        r"\b(?:perfume feminino|perfume masculino|perfume unissex|"
        r"body splash|eau de parfum|eau de toilette|parfum|colonia|fragrancia)\b",
    )),
    ("tech", (
        r"\b(?:smartphone|celular|iphone|android|tablet|notebook|computador|"
        r"fone bluetooth|fone de ouvido|headphone|caixa de som bluetooth|"
        r"smartwatch|relogio inteligente|power bank|carregador usb|"
        r"carregador sem fio|cabo usb|adaptador usb|hub usb|webcam|camera wifi|"
        r"camera de seguranca|monitor|ssd|memoria ram|placa de video|"
        r"teclado mecanico|mouse sem fio|suporte para celular|suporte de celular|"
        r"tripé para celular|tripé celular|projetor|roteador|microfone usb)\b",
    )),
    ("casa", (
        r"\b(?:cozinha|panela|air fryer|fritadeira|liquidificador|"
        r"cafeteira|chaleira|talheres|utensilios domesticos|"
        r"organizador de cozinha|organizador para cozinha|pote hermetico|"
        r"marmita|cortina|tapete para sala|cama|travesseiro|"
        r"ventilador|luminaria|lampada|mesa|cadeira|sofa|"
        r"limpeza domestica|aspirador de po|escova de limpeza|"
        r"prateleira|organizador de armario|organizador domestico)\b",
    )),
)

_COMPILED = tuple(
    (category, tuple(re.compile(pattern) for pattern in patterns))
    for category, patterns in _RULES
)


def classify_product_category(name: object, current_category: str) -> str:
    """Return a category only when the title contains a high-confidence signal."""
    normalized = _normalize(name)
    current = str(current_category or "util").strip().lower()
    if not normalized:
        return current if current else "util"

    # Contextual exclusions prevent common cross-category false positives.
    if re.search(r"\b(?:aromatizador|perfume) de carro\b", normalized):
        return "auto"
    if re.search(r"\b(?:expositor|organizador|prateleira) de perfumes?\b", normalized):
        return "util"
    if re.search(r"\b(?:pulverizador|pistola) de tinta\b", normalized):
        return "tools"
    if re.search(r"\b(?:suporte|porta) (?:para )?(?:celular|telefone)\b", normalized) and re.search(r"\b(?:moto|motocicleta|carro|veicular)\b", normalized):
        return "auto"

    matches = []
    for category, patterns in _COMPILED:
        if any(pattern.search(normalized) for pattern in patterns):
            matches.append(category)

    if not matches:
        return current if current else "util"

    # When two categories match, use a narrow, explicit priority only for
    # products whose primary identity is clear from the title.
    if "games" in matches:
        return "games"
    if "auto" in matches and re.search(r"\b(?:carro|moto|automotivo|veicular|capacete|pneu)\b", normalized):
        return "auto"
    if "fitness" in matches:
        return "fitness"
    if "agro" in matches:
        return "agro"
    if "tools" in matches:
        return "tools"
    if "beauty" in matches:
        return "beauty"
    if "perfume" in matches:
        return "perfume"
    if "tech" in matches:
        return "tech"
    if "casa" in matches:
        return "casa"
    return current if current in {"util", "tech", "auto", "casa", "tools", "perfume", "agro", "beauty", "fitness", "games"} else matches[0]
