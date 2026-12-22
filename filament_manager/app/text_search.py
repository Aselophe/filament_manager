"""Recherche de texte : tous les mots doivent être trouvés, dans n'importe quel ordre, sans tenir compte des
accents, des majuscules ni de la forme des apostrophes. Même règle que static/js/text-search.js."""
import re
import unicodedata
from typing import Optional

_NUMBER = re.compile(r"(?:n[°º]|#)\s*(\d{1,9})[.,;]?(?!\S)")


def fold(text: Optional[str]) -> str:
    """« Vert Forêt » → « vert foret »."""
    plain = unicodedata.normalize("NFD", text or "").replace("’", "'").replace("œ", "oe").replace("Œ", "oe")
    return "".join(c for c in plain if not unicodedata.combining(c)).casefold()


def matcher(q: Optional[str]):
    """Prépare la recherche `q` ; renvoie trouve(champs, number=None). « n° 12 » et « #12 » ne visent que le
    numéro ; un nombre seul est cherché dans les textes, ou doit être exactement le numéro."""
    needle = fold(q)
    numbers = _NUMBER.findall(needle)
    words = _NUMBER.sub(" ", needle).split()

    def matches(fields, number: Optional[int] = None) -> bool:
        if any(number != int(n) for n in numbers):
            return False
        hay = " ".join(fold(f) for f in fields)
        return all(w in hay or w == str(number) for w in words)

    return matches
