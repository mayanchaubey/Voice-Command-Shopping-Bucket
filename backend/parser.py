"""
parser.py

Deterministic, rule-based natural language command parser for the
Voice Shopping Assistant.

Design notes:
- No FastAPI / DB imports here. Pure functions only, so this module can
  be unit tested in isolation and swapped for an LLM-based parser later
  without touching any other layer.
- The parser is intentionally simple: normalize -> detect intent ->
  extract quantity/unit -> extract item. Each step is its own function
  so behavior is easy to reason about and extend.
"""

import re
from dataclasses import dataclass, field
from typing import Optional


# ---------------------------------------------------------------------------
# Output contract
# ---------------------------------------------------------------------------

@dataclass
class ParsedCommand:
    intent: str                    # ADD | REMOVE | UPDATE | CLEAR | SEARCH | UNKNOWN
    item: Optional[str] = None
    quantity: Optional[int] = None
    unit: Optional[str] = None
    raw_text: str = ""
    error: Optional[str] = None    # populated when intent == UNKNOWN


# ---------------------------------------------------------------------------
# Vocabulary / lookup tables
# ---------------------------------------------------------------------------

# Words that map to a numeric value. Extend as needed.
WORD_NUMBERS = {
    "a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "dozen": 12,
}

# Known unit words (kept small and explicit per MVP scope).
KNOWN_UNITS = {
    "bottle", "bottles",
    "packet", "packets", "pack", "packs",
    "kg", "kgs", "kilogram", "kilograms",
    "gram", "grams", "g",
    "liter", "litre", "liters", "litres", "l",
    "dozen",
    "loaf", "loaves",
    "can", "cans",
    "box", "boxes",
    "bag", "bags",
}

# Filler words stripped during normalization. Order doesn't matter here
# since we do whole-word removal.
FILLER_WORDS = {
    "please", "my", "the", "to", "list", "from", "of", "some", "a", "few",
}

# Intent trigger phrases, longest-first so multi-word phrases match
# before their single-word substrings would.
INTENT_PATTERNS: list[tuple[str, list[str]]] = [
    ("CLEAR", ["clear my shopping list", "clear shopping list", "clear my list",
               "clear the list", "clear list", "empty my list", "empty the list"]),
    ("SEARCH", ["find", "search for", "search", "look for", "look up"]),
    ("UPDATE", ["change", "update", "set"]),
    ("REMOVE", ["remove", "delete", "take off", "get rid of"]),
    ("ADD", ["add", "buy", "i need", "need", "get me", "get", "i want", "want"]),
]


# ---------------------------------------------------------------------------
# Step 1: normalization
# ---------------------------------------------------------------------------

def normalize(text: str) -> str:
    """Lowercase, strip punctuation, collapse whitespace."""
    text = text.lower().strip()
    text = re.sub(r"[^\w\s]", "", text)   # drop punctuation
    text = re.sub(r"\s+", " ", text)      # collapse whitespace
    return text


# ---------------------------------------------------------------------------
# Step 2: intent detection
# ---------------------------------------------------------------------------

def detect_intent(normalized_text: str) -> tuple[str, str]:
    """
    Returns (intent, remainder) where remainder is the normalized text
    with the matched trigger phrase removed from the front (or wherever
    it matched), ready for further extraction.
    """
    for intent, phrases in INTENT_PATTERNS:
        for phrase in phrases:
            pattern = rf"\b{re.escape(phrase)}\b"
            match = re.search(pattern, normalized_text)
            if match:
                remainder = (
                    normalized_text[:match.start()] + " " + normalized_text[match.end():]
                )
                remainder = re.sub(r"\s+", " ", remainder).strip()
                return intent, remainder

    return "UNKNOWN", normalized_text


# ---------------------------------------------------------------------------
# Step 3: quantity + unit extraction
# ---------------------------------------------------------------------------

def extract_quantity_and_unit(text: str) -> tuple[int, Optional[str], str]:
    """
    Finds a leading/embedded quantity (digit or word) and an optional
    unit immediately following it. Returns (quantity, unit, remaining_text).

    Defaults quantity to 1 if none found.
    """
    tokens = text.split()
    quantity = None
    unit = None
    consumed_indices: set[int] = set()

    for i, token in enumerate(tokens):
        if token.isdigit():
            quantity = int(token)
            consumed_indices.add(i)
        elif token in WORD_NUMBERS:
            quantity = WORD_NUMBERS[token]
            consumed_indices.add(i)
        else:
            continue

        # Check the next token for a unit word.
        if i + 1 < len(tokens) and tokens[i + 1] in KNOWN_UNITS:
            unit = _normalize_unit(tokens[i + 1])
            consumed_indices.add(i + 1)
        break  # only handle the first quantity found

    if quantity is None:
        quantity = 1

    remaining_tokens = [t for i, t in enumerate(tokens) if i not in consumed_indices]
    remaining_text = " ".join(remaining_tokens).strip()

    return quantity, unit, remaining_text


def _normalize_unit(unit: str) -> str:
    """Collapse plural/alt unit spellings to a canonical singular form."""
    mapping = {
        "bottles": "bottle",
        "packets": "packet", "packs": "pack",
        "kgs": "kg", "kilogram": "kg", "kilograms": "kg",
        "grams": "gram", "g": "gram",
        "liter": "liter", "litre": "liter", "liters": "liter", "litres": "liter", "l": "liter",
        "loaves": "loaf",
        "cans": "can",
        "boxes": "box",
        "bags": "bag",
    }
    return mapping.get(unit, unit)


# ---------------------------------------------------------------------------
# Step 4: item extraction (cleanup)
# ---------------------------------------------------------------------------

def extract_item(text: str) -> str:
    """Strip filler words and leftover whitespace to isolate the item name."""
    tokens = [t for t in text.split() if t not in FILLER_WORDS]
    item = " ".join(tokens).strip()
    return item


# ---------------------------------------------------------------------------
# Special case: UPDATE ("change milk quantity to 3")
# ---------------------------------------------------------------------------

def _parse_update(remainder: str, raw_text: str) -> ParsedCommand:
    """
    UPDATE commands have a distinct shape: "<item> quantity to <number>"
    or "<item> to <number>". We look for a trailing number and treat
    everything before "quantity"/"to" as the item.
    """
    text = remainder
    text = re.sub(r"\bquantity\b", "", text)
    text = re.sub(r"\s+", " ", text).strip()

    # Expect: "<item> to <number>"
    match = re.search(r"^(.*?)\bto\b\s*(\d+|[a-z]+)$", text)
    if not match:
        return ParsedCommand(
            intent="UNKNOWN", raw_text=raw_text,
            error="Couldn't find a new quantity in the update command."
        )

    item_part = match.group(1).strip()
    qty_part = match.group(2).strip()

    if qty_part.isdigit():
        quantity = int(qty_part)
    elif qty_part in WORD_NUMBERS:
        quantity = WORD_NUMBERS[qty_part]
    else:
        return ParsedCommand(
            intent="UNKNOWN", raw_text=raw_text,
            error=f"Invalid quantity: '{qty_part}'"
        )

    item = extract_item(item_part)
    if not item:
        return ParsedCommand(
            intent="UNKNOWN", raw_text=raw_text,
            error="Couldn't identify which item to update."
        )

    if quantity <= 0:
        return ParsedCommand(
            intent="UNKNOWN", raw_text=raw_text,
            error="Quantity must be greater than zero."
        )

    return ParsedCommand(intent="UPDATE", item=item, quantity=quantity, raw_text=raw_text)


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def parse_command(text: str) -> ParsedCommand:
    """
    Main entry point. Takes raw recognized speech text and returns a
    ParsedCommand.
    """
    if not text or not text.strip():
        return ParsedCommand(intent="UNKNOWN", raw_text=text or "", error="Empty input.")

    normalized = normalize(text)
    intent, remainder = detect_intent(normalized)

    if intent == "UNKNOWN":
        return ParsedCommand(
            intent="UNKNOWN", raw_text=text,
            error="I couldn't understand that command."
        )

    if intent == "CLEAR":
        return ParsedCommand(intent="CLEAR", raw_text=text)

    if intent == "UPDATE":
        return _parse_update(remainder, text)

    if intent == "SEARCH":
        item = extract_item(remainder)
        if not item:
            return ParsedCommand(
                intent="UNKNOWN", raw_text=text,
                error="Couldn't identify what to search for."
            )
        return ParsedCommand(intent="SEARCH", item=item, raw_text=text)

    if intent == "REMOVE":
        item = extract_item(remainder)
        if not item:
            return ParsedCommand(
                intent="UNKNOWN", raw_text=text,
                error="Couldn't identify which item to remove."
            )
        return ParsedCommand(intent="REMOVE", item=item, raw_text=text)

    if intent == "ADD":
        quantity, unit, remaining = extract_quantity_and_unit(remainder)
        item = extract_item(remaining)
        if not item:
            return ParsedCommand(
                intent="UNKNOWN", raw_text=text,
                error="Couldn't identify which item to add."
            )
        return ParsedCommand(intent="ADD", item=item, quantity=quantity, unit=unit, raw_text=text)

    # Should be unreachable, but keep a safe fallback.
    return ParsedCommand(intent="UNKNOWN", raw_text=text, error="Unrecognized command.")