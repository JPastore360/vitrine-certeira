"""Conservative product-category corrections shared by collection and catalog build."""
from __future__ import annotations

import re
import unicodedata


def _normalize(value: object) -> str:
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = "".join(char for char in text if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


_SKINCARE = re.compile(
    r"\b(?:skincare|serum|protetor solar|hidratante (?:facial|labial|corporal)|"
    r"creme hidratante|creme para olhos|gel de limpeza|mascara labial|cuidados labiais|"
    r"oleo labial|bepantol derma|retinal|retinol|niacinamida|ampoule|centella|"
    r"renovadores faciais)\b"
)
_PERFUME = re.compile(r"\b(?:perfume|parfum|eau de|body splash|colonia|fragrancia)\b")
_NON_COSMETIC_DEVICE = re.compile(r"\b(?:massageador facial|limpador facial eletrico|escova de limpeza facial eletrica)\b")


def classify_product_category(name: object, current_category: str) -> str:
    """Move only unambiguous personal-care products to beauty; preserve fragrance and devices."""
    normalized = _normalize(name)
    if current_category == "beauty" or not _SKINCARE.search(normalized):
        return current_category
    if _PERFUME.search(normalized) or _NON_COSMETIC_DEVICE.search(normalized):
        return current_category
    return "beauty"
