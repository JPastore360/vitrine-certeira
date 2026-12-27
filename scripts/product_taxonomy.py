"""Product taxonomy rules shared by Shopee collection and static catalog generation.

The classifier is deliberately conservative: it moves a product only when its
name contains a strong, category-specific signal. Ambiguous multi-use items keep
their current category instead of being guessed.
"""
from __future__ import annotations

import re
import unicodedata


CATEGORY_LABELS = {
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


def _normalize(value: object) -> str:
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = "".join(char for char in text if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def _rx(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern)


# Order is intentional: specific use-cases precede broad electronics/home terms.
_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("fitness", _rx(
        r"\b(?:halter(?:es)?|anilhas?|kettlebell|caneleiras?|barra fixa|barra de porta|"
        r"banco supino|banco de musculacao|estacao de musculacao|estacao academia|esteira eletrica|esteira ergometrica|bicicleta ergometrica|bike spinning|eliptico|step fitness|bola pilates|"
        r"corda de pular|corda pular|pular corda|corda naval|exercicios em casa|treinar em casa|colchonete(?: de)? (?:academia|yoga|pilates|exercicio)|"
        r"tapete (?:de )?(?:yoga|pilates)|faixa elastica|elastico (?:de )?(?:treino|musculacao)|"
        r"luvas? (?:de )?(?:academia|musculacao|treino)|munhequeira treino|"
        r"strap(?:s)? musculacao|whey protein|creatina|pre treino|shaker fitness|"
        r"acessorios? fitness|kit academia|kit musculacao|equipamento de musculacao)\b"
    )),
    ("auto", _rx(
        r"\b(?:automotivo|automotiva|veicular|carro|moto|motocicleta|"
        r"suporte (?:para )?celular (?:de |para )?(?:moto|motocicleta|carro)|"
        r"carregador (?:de |para )?(?:carro|veicular)|carregador de bateria automotivo|som automotivo|"
        r"tapete automotivo|cera automotiva|scanner automotivo|"
        r"bateria automotiva|pneu|retrovisor|capacete|compressor automotivo|"
        r"aspirador automotivo|limpeza automotiva|peca automotiva)\b"
    )),
    ("agro", _rx(
        r"\b(?:jardinagem|jardim|horta|irrigacao|mangueira de jardim|"
        r"pulverizador agricola|pulverizador costal|rocadeira|motosserra|"
        r"serrote podador|podador de galhos|poda de galhos|ferramentas? de jardinagem|"
        r"kit ferramentas? jardinagem|plantio|plantadeira|fazenda|sitio|vida rural|"
        r"agricola|agricultura|cerca eletrica rural)\b"
    )),
    ("games", _rx(
        r"\b(?:gamer|gaming|playstation|ps[345]|xbox|nintendo switch|"
        r"controle (?:para |de )?(?:ps[345]|playstation|xbox|switch)|"
        r"gamepad|headset gamer|mouse gamer|teclado gamer|volante gamer|"
        r"acessorios? gamer|console de videogame|jogos? para console)\b"
    )),
    ("tools", _rx(
        r"\b(?:furadeira|parafusadeira|esmerilhadeira|lixadeira|serra circular|"
        r"serra tico tico|serra eletrica|chave de impacto|chave de fenda|"
        r"alicate|broca|bits para parafusadeira|jogo de ferramentas|kit ferramentas?|"
        r"ferramentas? eletricas?|ferramentas? manuais?|trena|nivel a laser|"
        r"pistola de pintura|compressor de ar|solda eletrica|maquina de solda|"
        r"torquimetro|macaco hidraulico)\b"
    )),
    ("beauty", _rx(
        r"\b(?:skincare|serum facial|serum para|protetor solar|hidratante facial|"
        r"hidratante labial|creme hidratante|creme para olhos|gel de limpeza facial|"
        r"mascara facial|mascara labial|oleo labial|bepantol derma|retinal|retinol|"
        r"niacinamida|ampoule|centella|renovadores faciais|maquiagem|make up|"
        r"base facial|corretivo facial|batom|blush|rimel|esmalte|unhas postiças|"
        r"kit manicure|kit pedicure|esponjas? para maquiagem|pincel de maquiagem)\b"
    )),
    ("perfume", _rx(
        r"\b(?:perfume|perfumes|perfume feminino|perfume masculino|perfume importado|"
        r"eau de parfum|eau de toilette|eau de cologne|body splash|"
        r"parfum|colonia feminina|colonia masculina|fragrancia feminina|"
        r"fragrancia masculina|kit perfume)\b"
    )),
    ("tech", _rx(
        r"\b(?:smartphone|celular|iphone|tablet|notebook|laptop|computador|"
        r"smartwatch|relogio inteligente|fone bluetooth|fone de ouvido|headphone|"
        r"headset bluetooth|earbuds|auricular|power bank|carregador usb|"
        r"carregador tipo c|cabo usb|hub usb|adaptador usb|camera wifi|webcam|"
        r"monitor gamer|monitor para pc|ssd|memoria ram|placa de video|"
        r"roteador|repetidor wifi|caixa de som bluetooth|projetor|"
        r"suporte para celular|suporte de celular|acessorio para celular|"
        r"eletronicos?)\b"
    )),
    ("casa", _rx(
        r"\b(?:cozinha|panela|air fryer|fritadeira|liquidificador|batedeira|"
        r"sanduicheira|cafeteira|pipoqueira|pote hermetico|marmita|"
        r"organizador(?:es)?(?: para| de)? (?:casa|cozinha|banheiro|quarto|geladeira)|"
        r"necessaire|sapateira|mesa de cabeceira|"
        r"esteira para sofa|porta copos para sofa|cama pet|cama para cachorro|"
        r"ventilador|luminaria|cortina|tapete para sala|limpeza domestica|"
        r"escova de limpeza|mop|tira manchas|percarbonato|sabao em po|"
        r"utensilios? domesticos?|utilidades? de cozinha|garrafa termica|"
        r"potes? (?:de )?(?:vidro|mantimentos|alimentos))\b"
    )),
)


def classify_product_category(name: object, current_category: str) -> str:
    """Return a corrected category only when the product name has a strong signal."""
    normalized = _normalize(name)
    current = str(current_category or "util").strip().lower()
    for category, pattern in _RULES:
        if pattern.search(normalized):
            # A phone/watch/headphone remains technology even if fitness is only its use.
            if category == "fitness" and re.search(
                r"\b(?:smartwatch|relogio inteligente|fone|headphone|celular)\b",
                normalized,
            ):
                return "tech"
            # Fragrance holders and car/home scent products are not perfume offers.
            if category == "perfume" and re.search(
                r"\b(?:aromatizador|difusor|odorizador|expositor|organizador)\b",
                normalized,
            ):
                return "util" if re.search(r"\b(?:expositor|organizador)\b", normalized) else current
            # Storage/accessory products mentioning makeup are not cosmetic products.
            if category == "beauty" and re.search(
                r"\b(?:organizador|necessaire|porta maquiagem|expositor|bolsa)\b",
                normalized,
            ):
                return "util" if current in {"beauty", "casa"} else current
            return category
    return current


def category_label(category: str) -> str:
    """Human-readable category label used by every ingestion path."""
    key = str(category or "util").strip().lower()
    return CATEGORY_LABELS.get(key, CATEGORY_LABELS["util"])
