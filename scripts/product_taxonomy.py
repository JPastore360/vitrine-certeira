"""Shared, conservative product taxonomy for the Vitrine Certeira catalog."""
from __future__ import annotations

import re
import unicodedata


def _normalize(value: object) -> str:
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = "".join(char for char in text if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


# Specific product signals. Generic usage words (fitness, academia, carro,
# mesa, USB) must not override the product's actual identity.
_RULES: dict[str, tuple[str, ...]] = {
    "games": (
        r"\b(?:playstation|ps[345]|xbox|nintendo|switch|gamepad|controle gamer|"
        r"headset gamer|mouse gamer|teclado gamer|cadeira gamer|console gamer|"
        r"free fire|jogo para pc|jogos para pc|acessorio gamer|mobilador gamer|suporte gamer|porta controle videogame|fone de ouvido gamer)\b",
    ),
    "auto": (
        r"\b(?:automotivo|automotiva|acessorios automotivos|veicular|"
        r"motocicleta|motos?|carro|carros|capacete|pneu|retrovisor|scanner automotivo|"
        r"tapete automotivo|som automotivo|limpeza automotiva|"
        r"aromatizador de carro|perfume automotivo|carregador veicular|"
        r"suporte.{0,25}(?:moto|motocicleta|painel do carro)|"
        r"(?:moto|motocicleta).{0,25}suporte.{0,20}(?:celular|telefone|gps)|"
        r"auxiliar de partida|bomba de ar.{0,35}(?:carro|pneu)|lavagem de carro|lavagem de moto|lavar carro|pulverizador.{0,30}(?:carro|moto)|relogio de carro|"
        r"compressor.{0,35}(?:carro|pneu)|aspirador.{0,25}carro|farol led|lampada de farol|lampada farol|lampada.{0,20}farol|farol.{0,20}lampada|farol h[1-7]|lampada.{0,15}moto|revitalizador de farol|restaurador de farol|polidor de farol|snow foam|lavagem de carro|lavagem automotiva|pulverizador de espuma.{0,25}carro|limpa banco de carro|"
        r"limpador.{0,25}parabrisa|estofado automotivo)\b",
    ),
    "fitness": (
        r"\b(?:halteres?|anilhas?|kettlebell|faixa elastica.{0,20}(?:treino|exercicio)|"
        r"elastico.{0,20}(?:treino|academia)|colchonete.{0,20}(?:academia|exercicio|yoga|pilates)|"
        r"tapete.{0,20}(?:yoga|pilates|exercicio)|corda de pular|pular corda|"
        r"banco supino|barra fixa|luva.{0,15}(?:academia|treino)|"
        r"acessorios fitness|equipamento de treino|kit academia|"
        r"rolo de liberacao miofascial|rolo miofascial|bola de pilates|bolsa fitness|pochete.{0,20}fitness|bracadeira de celular.{0,20}(?:corrida|treino|academia))\b",
    ),
    "agro": (
        r"\b(?:rocadeira|motosserra|pulverizador.{0,25}(?:agricola|manual|costal)|"
        r"irrigacao|jardinagem|mangueira de jardim|ferramentas? de jardim|"
        r"ferramentas? de jardinagem|poda de galhos|podador de galhos|"
        r"horta|plantio|agricola|agricultura|ordenha|rural|fazenda|serrote.{0,30}(?:poda|galhos)|podador de galhos|vassoura.{0,30}(?:grama|jardim)|carregador.{0,60}(?:rocadeira|soprador|motosserra)|"
        r"soprador de folhas)\b",
    ),
    "tools": (
        r"\b(?:furadeira|parafusadeira|lixadeira|esmerilhadeira|"
        r"jogo de chaves|chave de impacto|alicate|broca|serra eletrica|"
        r"serrote|ferramentas eletricas|kit ferramentas|ferramenta profissional|"
        r"pistola de pintura|pulverizador de tinta|compressor de pintura)\b",
    ),
    "beauty": (
        r"\b(?:skincare|skin care|serum|protetor solar|hidratante facial|"
        r"hidratante labial|hidratante corporal|creme hidratante|creme facial|"
        r"creme para olhos|gel de limpeza facial|gel de limpeza suave|mascara facial|oleo labial|"
        r"retinol|retinal|niacinamida|ampoule|centella|acnezil|gel acne|anti acne|cuticle|nail|esponja de unha|aplicador de unha|kit facial|tratamento facial|escova facial|massageador facial|gua sha|drenagem linfatica|elastico de cabelo|xuxinha|maquiagem|batom|"
        r"base facial|corretivo|esponja de maquiagem|manicure|pedicure|"
        r"lixa de unha|esponjas? de unha|aplicador.{0,20}unha|esmalte|cuidados com a pele|renovadores faciais|"
        r"cosmetico|lixador de pe|esfoliador de pe)\b",
    ),
    "perfume": (
        r"\b(?:perfume feminino|perfume masculino|perfume unissex|"
        r"body splash|eau de parfum|eau de toilette|parfum|colonia|fragrancia)\b",
    ),
    "tech": (
        r"\b(?:smartphone|celular|iphone|tablet|notebook|computador|"
        r"fone bluetooth|fone de ouvido|headphone|caixa de som bluetooth|"
        r"smartwatch|smartchwatch|smart band|pulseira inteligente|relogio inteligente|relogio esportivo|relogio bluetooth|relogio masculino.{0,20}bluetooth|garmin|pelicula.{0,25}garmin|power bank|carregador usb|"
        r"carregador sem fio|cabo usb|adaptador usb|hub usb|webcam|"
        r"camera wifi|camera de seguranca|camera seguranca|camera lampada|monitor|ssd|memoria ram|"
        r"placa de video|teclado mecanico|mouse sem fio|suporte para celular|"
        r"suporte de celular|projetor|roteador|microfone usb|"
        r"suporte para smartphone|suporte para tablet)\b",
    ),
    "casa": (
        r"\b(?:cozinha|panela|air fryer|fritadeira|liquidificador|cafeteira|"
        r"chaleira|talheres|utensilios domesticos|organizador de cozinha|"
        r"organizador para cozinha|pote hermetico|potes|marmita|cortina|"
        r"tapete para sala|cama|travesseiro|ventilador|luminaria|lampada|"
        r"mesas? de cabeceira|cadeira|sofa|limpeza domestica|aspirador de po|"
        r"escova de limpeza|prateleira|organizador de armario|suporte porta papel higienico|porta papel higienico|"
        r"organizador domestico|suporte shampoo|porta shampoo|suporte de parede para controle remoto|suporte para controle remoto|suportes? praticos de controle remoto|suportes? de parede.{0,25}controle|acessorios banheiro|cabide toalheiro|toalheiro|papeleira|cabide de banheiro|fita selante|fita dupla face|pulverizador portatil borrifador manual alta pressao|borrifador manual multiuso|cama pet|colchonete pet|colchao para carrinho|colchonete carrinho|almofada futon|"
        r"escorredor de louca|vassoura|rodo|saco a vacuo)\b",
    ),
}

_COMPILED = {
    category: tuple(re.compile(pattern) for pattern in patterns)
    for category, patterns in _RULES.items()
}

_VALID = {"util", "tech", "auto", "casa", "tools", "perfume", "agro", "beauty", "fitness", "games"}


def classify_product_category(name: object, current_category: str) -> str:
    """Reclassify only when title evidence is strong and the main item is clear."""
    normalized = _normalize(name)
    current = str(current_category or "util").strip().lower()
    if not normalized:
        return current if current in _VALID else "util"

    # Celimax Brightening Pore+ Dark Spot Cream is facial skincare, not fragrance.
    if re.search(r"\bcelimax brightening pore dark spot cream\b", normalized):
        return "beauty"

    # Daily feminine hygiene products are personal care, even when the listing mentions perfume.
    if re.search(r"\b(?:protetor diario|absorvente diario)\b", normalized):
        return "beauty"

    # Explicit product-level exceptions.
    # Product-first exceptions for gaming, vehicle-specific headsets and household items.
    if re.search(r"\b(?:suportes? praticos de controle remoto|suportes? de parede.{0,25}controle|suporte porta papel higienico|porta papel higienico)\b", normalized):
        return "casa"
    if re.search(r"\bsuportes? praticos de controle remoto\b", normalized):
        return "casa"
    if re.search(r"\b(?:suporte porta papel higienico|porta papel higienico)\b", normalized):
        return "casa"
    if re.search(r"\b(?:casinha plastica cachorro|casinha para cachorro|casinha pet|casinha de cachorro)\b", normalized):
        return "casa"
    if re.search(r"\b(?:colchonete de carrinho|colchonete carrinho|colchao para carrinho)\b", normalized):
        return "casa"
    if re.search(r"\b(?:corda de pular|pula corda)\b", normalized) and re.search(r"\b(?:infantil|brinquedo|crianca|criancas)\b", normalized):
        return "util"
    # Baby stroller/Moses-basket mattresses are nursery items, not workout mats.
    if re.search(r"\b(?:colchao|colchonete|almofada|fronha)\b", normalized) and re.search(r"\b(?:carrinho|moises|bebe|bebe conforto)\b", normalized):
        return "casa"
    if re.search(r"\brejunte\b", normalized):
        return "casa"
    # Nail-care tools are beauty products, not general workshop tools.
    if re.search(r"\b(?:unha|unhas|cuticula|cuticulas|nail|polygel)\b", normalized) and re.search(r"\b(?:lixa|lixadeira|motor|broca|cabine|manicure|pedicure|esmalte|gel|removedor|pincel|alongamento)\b", normalized):
        return "beauty"
    # Car-specific chargers and inflators belong to automotive even when they mention USB.
    if re.search(r"\b(?:adaptador de carro|carregador de carro|carregador carro|tomada de carregador para carro)\b", normalized):
        return "auto"
    if re.search(r"\b(?:bomba de ar|compressor|inflator)\b", normalized) and re.search(r"\b(?:carro|pneu|automotivo|veicular)\b", normalized):
        return "auto"
    if re.search(r"\b(?:serrote|serra|podador).{0,35}(?:poda|galhos|jardim|jardinagem)\b", normalized):
        return "agro"
    if re.search(r"\bvassoura\b", normalized) and re.search(r"\b(?:grama|jardim|jardinagem)\b", normalized):
        return "agro"
    if re.search(r"\bcarregador.{0,60}(?:rocadeira|soprador|motosserra)\b", normalized):
        return "agro"
    if re.search(r"\bgamer\b|\bfree fire\b", normalized):
        return "games"
    if re.search(r"\b(?:fone|headset|intercomunicador).{0,45}(?:moto|motocicleta|capacete)\b|\b(?:moto|motocicleta|capacete).{0,45}(?:fone|headset|intercomunicador)\b", normalized):
        return "auto"
    if re.search(r"\b(?:lampiao|lanterna)\b", normalized) and re.search(r"\b(?:barraca|acampamento|camping|pesca)\b", normalized):
        return "util"
    if re.search(r"\b(?:projetor de luz noturna|luz noturna estrela|astronauta).{0,50}(?:galaxia|luminaria|decoracao)\b", normalized):
        return "casa"
    if re.search(r"\bsuporte para botijao de gas\b", normalized):
        return "casa"
    if re.search(r"\b(?:bolsa|pochete).{0,45}fitness\b", normalized):
        return "fitness"
    # Preserve electrical face-care devices in the tools category.
    if re.search(r"\b(?:limpador facial|massageador facial|escova facial) eletrico\b", normalized) or re.search(r"\bmassagem eletrica.{0,30}massageador facial\b", normalized):
        return current if current in _VALID else "tools"

    # Resolve ambiguous sprayers by their actual use before generic wording.
    if re.search(r"\bpulverizador de espuma.{0,80}lavar carro\b", normalized):
        return "auto"
    if re.search(r"\b(?:snow foam|lavagem automotiva|pulverizador.{0,30}automotivo)\b", normalized):
        return "auto"
    if re.search(r"\bmangueira\b", normalized) and re.search(r"\b(?:jardim|jardinagem|irrigacao|plantas)\b", normalized):
        return "agro"
    if re.search(r"\b(?:pulverizador|borrifador)\b", normalized) and re.search(r"\b(?:jardim|jardinagem|plantas|horta|irrigacao)\b", normalized):
        return "agro"
    if re.search(r"\b(?:lavagem de carro|lavagem de moto|lavar carro|pulverizador.{0,30}(?:carro|moto))\b", normalized):
        return "auto"
    if re.search(r"\b(?:pulverizador.{0,35}(?:garrafa pet|espuma)|pulverizador portatil borrifador manual alta pressao|borrifador manual multiuso)\b", normalized) and not re.search(r"\b(?:agricola|costal|jardinagem|jardim|horta|irrigacao|plantas|carro|moto|automotivo|veicular)\b", normalized):
        return "casa"
    if re.search(r"\bpula corda\b", normalized) and re.search(r"\bbrinquedo infantil\b", normalized):
        return "util"
    if re.search(r"\b(?:expositor|organizador|prateleira) de perfumes?\b", normalized):
        return "util"
    if re.search(r"\b(?:aromatizador|perfume) de carro\b", normalized):
        return "auto"
    if re.search(r"\b(?:pulverizador|pistola) de tinta\b", normalized):
        return "tools"
    if re.search(r"\b(?:cutelaria|lixa de unha|lixador de pe|esfoliador de pe)\b", normalized) and re.search(r"\b(?:manicure|pedicure|unha|esmalte)\b", normalized):
        return "beauty"
    if re.search(r"\b(?:suporte|porta).{0,90}(?:celular|telefone)\b", normalized) and re.search(r"\b(?:motos?|motocicletas?|carros?|veicular|automotivo)\b", normalized):
        return "auto"

    # Main-product evidence near the beginning weighs more than incidental
    # words later in the title (e.g. USB cable included with a blender).
    prefix = " ".join(normalized.split()[:12])
    scores: dict[str, int] = {}
    for category, patterns in _COMPILED.items():
        score = 0
        for pattern in patterns:
            if pattern.search(prefix):
                score += 5
            elif pattern.search(normalized):
                score += 1
        if score:
            scores[category] = score

    if not scores:
        return current if current in _VALID else "util"

    # Explicit primary nouns resolve frequent mixed-title cases.
    if re.search(r"\b(?:mobilador gamer|suporte gamer|porta controle videogame|fone de ouvido gamer|free fire|playstation|xbox|nintendo|gamepad)\b", prefix):
        return "games"
    if re.search(r"\b(?:kit ferramenta|kit ferramentas|ferramenta para reparo|chave magnetica precisao)\b", prefix):
        return "tools"
    if re.search(r"\b(?:automotivo|veicular|farol led|lampada de farol|lampada farol|lampada.{0,15}moto|aspirador.{0,25}carro|suporte.{0,35}(?:celular|telefone).{0,20}(?:moto|carro|veicular))\b", prefix):
        return "auto"
    if re.search(r"\b(?:bolsa fitness|pochete.{0,20}fitness|bracadeira de celular.{0,20}(?:corrida|treino|academia))\b", prefix):
        return "fitness"
    if re.search(r"\b(?:liquidificador|cafeteira|panela|air fryer|ventilador|mesas? de cabeceira|pote hermetico|marmita|escorredor de louca|cama pet)\b", prefix):
        return "casa"
    if re.search(r"\b(?:smartphone|celular|iphone|fone bluetooth|fone de ouvido|headphone|smartwatch|camera wifi|camera de seguranca|camera seguranca|camera lampada|webcam|projetor)\b", prefix):
        return "tech"
    if re.search(r"\b(?:halteres?|anilhas?|kettlebell|colchonete.{0,20}(?:academia|exercicio|yoga|pilates)|tapete.{0,20}(?:yoga|pilates)|corda de pular|banco supino|barra fixa)\b", prefix):
        return "fitness"
    if re.search(r"\b(?:rocadeira|motosserra|mangueira de jardim|irrigacao|jardinagem|ferramentas? de jardinagem)\b", prefix):
        return "agro"
    if re.search(r"\b(?:furadeira|parafusadeira|lixadeira|esmerilhadeira|pistola de pintura|serrote)\b", prefix):
        return "tools"

    ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    best_category, best_score = ranked[0]
    second_score = ranked[1][1] if len(ranked) > 1 else 0
    if best_score < 4 or best_score - second_score < 2:
        return current if current in _VALID else "util"
    return best_category
