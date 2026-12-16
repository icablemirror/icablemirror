"""Sprawdza, czy teksty do Microsoft Store mieszczą się w limitach i zasadach sklepu."""

import re
import sys
from pathlib import Path

LISTING = Path(__file__).parents[1] / "store" / "listing-en.md"
# Limit uwag dla recenzenta i uzasadnienia nie jest opisany w dokumentacji; przyjęte ostrożnie.
LIMITS = {
    "Short description": 270, "Description": 10_000, "Copyright and trademark info": 200,
    "Restricted capability: runFullTrust": 500, "Notes for certification": 2_000,
}
LISTS = {"Product features": (20, 200), "Search terms": (7, 40), "Additional system requirements": (11, 200)}


def problems(text: str) -> list[str]:
    sections = dict(re.findall(r"^## (.+?)\n\n(.*?)(?=\n\n## |\Z)", text.strip(), re.M | re.S))
    found = []
    for name, limit in LIMITS.items():
        size = len(sections[name])
        print(f"{name}: {size}/{limit}")
        if size > limit:
            found.append(f"{name}: za długie")
    for name, (count, limit) in LISTS.items():
        items = [line.removeprefix("- ") for line in sections[name].splitlines()]
        print(f"{name}: {len(items)}/{count}")
        if len(items) > count or max(map(len, items)) > limit:
            found.append(f"{name}: za dużo albo za długie pozycje")
    if sum(len(line.split()) for line in sections["Search terms"].splitlines()) - len(
        sections["Search terms"].splitlines()
    ) > 21:
        found.append("Search terms: ponad 21 słów")
    return found


if __name__ == "__main__":
    sys.exit("\n".join(problems(LISTING.read_text("utf-8"))) or None)
