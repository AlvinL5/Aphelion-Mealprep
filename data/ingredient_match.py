"""Map the words a user types onto identifiers in the ingredient table.

The ingredient table is keyed by identifiers such as ``white_rice_enriched``
and ``egg_whole_raw``. A request written by a person says "white rice" and
"eggs", so comparing the two as strings silently excludes nothing. This module
folds case, punctuation, word separators and simple plurals, then accepts an
entry when every word of it appears in an ingredient's name or display name.
Anything that still matches nothing is reported back instead of being dropped.
"""
import re
from dataclasses import dataclass

import pandas as pd

_WORDS = re.compile(r"[^a-z0-9]+")


def _singular(token: str) -> str:
    """Fold a regular English plural onto its singular form."""
    if len(token) > 4 and token.endswith("ies"):
        return token[:-3] + "y"
    if len(token) > 4 and token.endswith(("oes", "ses", "xes", "zes", "ches", "shes")):
        return token[:-2]
    if len(token) > 3 and token.endswith("s") and not token.endswith("ss"):
        return token[:-1]
    return token


def normalize_tokens(text: str) -> set[str]:
    """Lowercase word tokens with plurals folded, e.g. ``"White Rice"`` -> {white, rice}."""
    return {_singular(word) for word in _WORDS.split(str(text).lower()) if word}


@dataclass(frozen=True)
class ExclusionResolution:
    """Outcome of matching requested exclusions against the ingredient table."""

    names: tuple[str, ...]
    unmatched: tuple[str, ...]


def _searchable_tokens(ingredients: pd.DataFrame) -> dict[str, set[str]]:
    tokens = {}
    for name, display_name in zip(ingredients["name"], ingredients["display_name"]):
        tokens[name] = normalize_tokens(name) | normalize_tokens(display_name)
    return tokens


def resolve_exclusions(requested: list[str], ingredients: pd.DataFrame) -> ExclusionResolution:
    """Resolve requested exclusions to ingredient identifiers.

    An entry matches every ingredient whose name or display name contains all of
    the entry's words, so "eggs" matches ``egg_whole_raw`` and "chicken breast"
    matches both the skin-on and skinless cuts. Entries that match nothing are
    returned in ``unmatched`` so the caller can tell the user which exclusions
    were not applied.
    """
    tokens = _searchable_tokens(ingredients)
    matched: set[str] = set()
    unmatched: list[str] = []
    seen: set[str] = set()
    for entry in requested:
        if not isinstance(entry, str):
            continue
        cleaned = " ".join(entry.split())
        if not cleaned or cleaned.lower() in seen:
            continue
        seen.add(cleaned.lower())
        query = normalize_tokens(cleaned)
        hits = {name for name, have in tokens.items() if query and query <= have}
        if hits:
            matched |= hits
        else:
            unmatched.append(cleaned)
    return ExclusionResolution(names=tuple(sorted(matched)), unmatched=tuple(unmatched))
