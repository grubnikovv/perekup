"""Pure-Python normalizer: raw text from a source → catalog ids.

Works on an in-memory index of the catalog (a few thousand aliases), so it is fast, deterministic and
testable without a database. Matching rules:
  * text is canonicalized: lower case, ё→е, only letters and digits ("X-Trail" → "xtrail");
  * make: longest leading n-gram that is a make alias (or a fuzzy match ≥ 0.85);
  * model: longest n-gram after the make that is a model alias of that make; without a make,
    a model alias that is unique across all makes and is not a bare number;
  * generation: an alias of that model in the remaining tokens, else inferred from the year.
"""

import re
import uuid
from dataclasses import dataclass, field
from difflib import get_close_matches

_NON_ALNUM = re.compile(r"[^0-9a-zа-я]+")
_YEAR = re.compile(r"\b(19[5-9]\d|20[0-4]\d)\b")


def canon(text: str) -> str:
    return _NON_ALNUM.sub("", text.lower().replace("ё", "е"))


def tokens(text: str) -> list[str]:
    t = text.lower().replace("ё", "е")
    return [x for x in re.split(r"[\s,;/()]+", t) if x]


@dataclass(frozen=True)
class Gen:
    id: uuid.UUID
    model_id: uuid.UUID
    name: str
    year_from: int
    year_to: int | None
    aliases: frozenset[str]


@dataclass
class CatalogIndex:
    make_aliases: dict[str, uuid.UUID] = field(default_factory=dict)
    model_aliases: dict[uuid.UUID, dict[str, uuid.UUID]] = field(default_factory=dict)  # make_id → alias → model
    model_make: dict[uuid.UUID, uuid.UUID] = field(default_factory=dict)
    generations: dict[uuid.UUID, list[Gen]] = field(default_factory=dict)  # model_id → gens
    global_models: dict[str, set[uuid.UUID]] = field(default_factory=dict)

    def add_make(self, make_id: uuid.UUID, names: list[str]) -> None:
        for n in names:
            if c := canon(n):
                self.make_aliases[c] = make_id

    def add_model(self, model_id: uuid.UUID, make_id: uuid.UUID, names: list[str]) -> None:
        self.model_make[model_id] = make_id
        bucket = self.model_aliases.setdefault(make_id, {})
        for n in names:
            if c := canon(n):
                bucket[c] = model_id
                self.global_models.setdefault(c, set()).add(model_id)

    def add_generation(self, gen: Gen) -> None:
        self.generations.setdefault(gen.model_id, []).append(gen)


@dataclass
class Match:
    make_id: uuid.UUID | None = None
    model_id: uuid.UUID | None = None
    generation_id: uuid.UUID | None = None
    year: int | None = None
    confidence: str = "none"  # exact | fuzzy | year_inferred | partial | none
    notes: list[str] = field(default_factory=list)

    @property
    def matched(self) -> bool:
        return self.model_id is not None


def _ngrams(toks: list[str], start: int, max_n: int) -> list[tuple[int, str]]:
    """(end_index, canonical) for n-grams starting at `start`, longest first."""
    out = []
    for n in range(min(max_n, len(toks) - start), 0, -1):
        out.append((start + n, canon("".join(toks[start : start + n]))))
    return out


def _find_make(index: CatalogIndex, toks: list[str]) -> tuple[uuid.UUID | None, int, bool]:
    for start in range(len(toks)):
        for end, c in _ngrams(toks, start, 3):
            if c in index.make_aliases:
                return index.make_aliases[c], end, False
    for start in range(min(2, len(toks))):
        close = get_close_matches(canon(toks[start]), list(index.make_aliases), n=1, cutoff=0.85)
        if close and len(close[0]) >= 3:
            return index.make_aliases[close[0]], start + 1, True
    return None, 0, False


def _find_model(
    index: CatalogIndex, make_id: uuid.UUID, toks: list[str], start: int
) -> tuple[uuid.UUID | None, int, bool]:
    bucket = index.model_aliases.get(make_id, {})
    for s in range(start, len(toks)):
        for end, c in _ngrams(toks, s, 4):
            if c in bucket:
                return bucket[c], end, False
    if start < len(toks):
        close = get_close_matches(canon(toks[start]), [a for a in bucket if len(a) >= 3], n=1, cutoff=0.85)
        if close:
            return bucket[close[0]], start + 1, True
    return None, start, False


def _find_model_global(index: CatalogIndex, toks: list[str]) -> tuple[uuid.UUID | None, int]:
    for s in range(len(toks)):
        for end, c in _ngrams(toks, s, 4):
            ids = index.global_models.get(c)
            if ids and len(ids) == 1 and not c.isdigit() and len(c) >= 3:
                return next(iter(ids)), end
    return None, 0


def generation_for_year(gens: list[Gen], year: int) -> Gen | None:
    fitting = [g for g in gens if g.year_from <= year <= (g.year_to or 9999)]
    if not fitting:
        return None
    # Overlapping years (restyling, model change): the newest generation is the usual case on the market.
    return max(fitting, key=lambda g: g.year_from)


def match_title(index: CatalogIndex, text: str, year: int | None = None) -> Match:
    """Normalize a free-text title like "Тойота Камри 70 2019" or "VW Polo седан"."""
    result = Match()
    raw_year = _YEAR.search(text)
    result.year = year or (int(raw_year.group(1)) if raw_year else None)
    clean = _YEAR.sub(" ", text) if raw_year else text
    toks = tokens(clean)
    if not toks:
        return result

    make_id, pos, fuzzy_make = _find_make(index, toks)
    make_end = pos
    model_id: uuid.UUID | None = None
    fuzzy_model = False
    if make_id:
        model_id, pos, fuzzy_model = _find_model(index, make_id, toks, pos)
    if model_id is None:
        model_id, pos = _find_model_global(index, toks)
        make_end = 0
        if model_id:
            make_id = index.model_make[model_id]
    result.make_id, result.model_id = make_id, model_id
    if model_id is None:
        result.confidence = "partial" if make_id else "none"
        return result

    gens = index.generations.get(model_id, [])
    # Generation codes may come before the model ("ВАЗ 2170 Приора"): look at the tokens after the make.
    rest = toks[make_end:] if make_end < pos else toks[pos:]
    gen: Gen | None = None
    for s in range(len(rest)):
        for _, c in _ngrams(rest, s, 2):
            hits = [g for g in gens if c in g.aliases]
            if hits:
                gen = (
                    hits[0] if len(hits) == 1 else (generation_for_year(hits, result.year) if result.year else hits[-1])
                )
                break
        if gen:
            break
    confidence = "fuzzy" if (fuzzy_make or fuzzy_model) else "exact"
    if gen and result.year and not (gen.year_from - 1 <= result.year <= (gen.year_to or 9999) + 1):
        result.notes.append(f"год {result.year} не совпадает с поколением {gen.name}")
        gen = None
    if gen is None and result.year:
        gen = generation_for_year(gens, result.year)
        if gen:
            confidence = "year_inferred" if confidence == "exact" else confidence
    result.generation_id = gen.id if gen else None
    result.confidence = confidence
    return result


def match_parts(
    index: CatalogIndex, make: str | None, model: str | None, generation: str | None = None, year: int | None = None
) -> Match:
    """Normalize structured fields (CSV columns): joined into a title in a predictable order."""
    return match_title(index, " ".join(x for x in (make, model, generation) if x), year)


CITY_SLANG = {
    "спб": "Санкт-Петербург",
    "питер": "Санкт-Петербург",
    "санктпетербург": "Санкт-Петербург",
    "мск": "Москва",
    "екб": "Екатеринбург",
    "ебург": "Екатеринбург",
    "нск": "Новосибирск",
    "новосиб": "Новосибирск",
    "нн": "Нижний Новгород",
    "нижний": "Нижний Новгород",
    "ростов": "Ростов-на-Дону",
    "краснодар": "Краснодар",
}
