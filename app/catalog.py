"""
Fixed product catalog for the bakery.

Structure:
  canonical_name -> list of known aliases (EN / FR / PT)

The LLM is instructed to use ONLY the canonical keys.
The processor does a secondary alias-lookup as a safety net.
"""

PRODUCT_CATALOG: dict[str, list[str]] = {
    "baguette": [
        "baguette",
        "baguettes",
        # French
        "pain",
        "pains",
        # Portuguese
        "pão",
        "pãos",
        "pão francês",
        "paes",
    ],
    "croissant": [
        "croissant",
        "croissants",
        # Portuguese
        "croissant simples",
    ],
    "chocolate_croissant": [
        # French
        "pain au chocolat",
        "pains au chocolat",
        # English
        "chocolate croissant",
        "chocolate croissants",
        # Mixed
        "croissant chocolat",
        # Portuguese
        "croissant de chocolate",
        "croissant ao chocolate",
    ],
    "white_loaf": [
        # English
        "white loaf",
        "white loaves",
        "white bread",
        # French
        "pain blanc",
        # Portuguese
        "pão branco",
        "pao branco",
    ],
    "multigrain_loaf": [
        # English
        "multigrain",
        "multigrain loaf",
        "multigrain loaves",
        "multigrain bread",
        # French
        "pain multigrain",
        "pain aux céréales",
        "pain multicéréales",
        # Portuguese
        "pão multigrão",
        "pao multigrao",
        "pão integral",
    ],
}

# Flat reverse lookup: alias (lowercase) -> canonical name
ALIAS_MAP: dict[str, str] = {
    alias.lower(): canonical
    for canonical, aliases in PRODUCT_CATALOG.items()
    for alias in aliases
}

CATALOG_KEYS: list[str] = list(PRODUCT_CATALOG.keys())
