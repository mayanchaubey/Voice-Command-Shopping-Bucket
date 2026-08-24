"""
categories.py

Dedicated category lookup utility. Keeps category logic in one place
instead of scattering item->category mappings across the codebase.
"""

# Canonical item name (singular or plural, lowercase) -> category.
# Both singular and plural forms are listed explicitly to keep lookup
# a simple dict hit rather than relying on stemming heuristics.
CATEGORY_MAP: dict[str, str] = {
    # Dairy
    "milk": "Dairy",
    "cheese": "Dairy",
    "egg": "Dairy",
    "eggs": "Dairy",
    "butter": "Dairy",
    "yogurt": "Dairy",
    "curd": "Dairy",
    "paneer": "Dairy",

    # Produce
    "apple": "Produce",
    "apples": "Produce",
    "banana": "Produce",
    "bananas": "Produce",
    "tomato": "Produce",
    "tomatoes": "Produce",
    "onion": "Produce",
    "onions": "Produce",
    "potato": "Produce",
    "potatoes": "Produce",
    "carrot": "Produce",
    "carrots": "Produce",
    "spinach": "Produce",

    # Bakery
    "bread": "Bakery",
    "bun": "Bakery",
    "buns": "Bakery",
    "cake": "Bakery",

    # Snacks
    "biscuit": "Snacks",
    "biscuits": "Snacks",
    "chips": "Snacks",
    "cookie": "Snacks",
    "cookies": "Snacks",
    "namkeen": "Snacks",

    # Beverages
    "water": "Beverages",
    "juice": "Beverages",
    "coffee": "Beverages",
    "tea": "Beverages",
    "soda": "Beverages",

    # Staples
    "rice": "Staples",
    "flour": "Staples",
    "sugar": "Staples",
    "salt": "Staples",
    "oil": "Staples",
    "atta": "Staples",
    "dal": "Staples",
    "lentils": "Staples",
}

DEFAULT_CATEGORY = "Other"


def get_category(item_name: str) -> str:
    """
    Look up the category for a given item name. Case-insensitive,
    whitespace-trimmed. Falls back to DEFAULT_CATEGORY when unknown.
    """
    if not item_name:
        return DEFAULT_CATEGORY

    normalized = item_name.strip().lower()
    return CATEGORY_MAP.get(normalized, DEFAULT_CATEGORY)