"""Turkish-aware text normalization for safety triage."""

import re
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field

_TURKISH = str.maketrans(
    {
        "ç": "c",
        "Ç": "c",
        "ğ": "g",
        "Ğ": "g",
        "ı": "i",
        "I": "i",
        "İ": "i",
        "ö": "o",
        "Ö": "o",
        "ş": "s",
        "Ş": "s",
        "ü": "u",
        "Ü": "u",
        "â": "a",
        "Â": "a",
        "î": "i",
        "Î": "i",
        "û": "u",
        "Û": "u",
    }
)
_APOSTROPHES = re.compile(r"['’`´]")
_NON_WORD = re.compile(r"[^a-z0-9]+")


def fold(text: str) -> str:
    """Lowercase ASCII form of ``text`` with Turkish letters folded."""
    decomposed = unicodedata.normalize("NFKD", text.translate(_TURKISH))
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return _NON_WORD.sub(" ", _APOSTROPHES.sub("", stripped.casefold())).strip()


def _within_one_edit(a: str, b: str) -> bool:
    if a == b:
        return True
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        diffs = [i for i, (x, y) in enumerate(zip(a, b, strict=True)) if x != y]
        if len(diffs) == 1:
            return True
        if len(diffs) == 2:
            i, j = diffs
            return j == i + 1 and a[i] == b[j] and a[j] == b[i]
        return False
    short, long = (a, b) if len(a) < len(b) else (b, a)
    i = 0
    while i < len(short) and short[i] == long[i]:
        i += 1
    return short[i:] == long[i + 1 :]


@dataclass(frozen=True)
class Normalizer:
    collapse_repeats_from: int = 3
    aliases: tuple[tuple[str, str], ...] = ()
    fuzzy_min_length: int = 6
    fuzzy_stems: tuple[str, ...] = ()
    fuzzy_ignore: tuple[str, ...] = ()
    _repeats: re.Pattern[str] = field(init=False, repr=False, compare=False)
    _by_initial: dict[str, tuple[tuple[str, str], ...]] = field(
        init=False, repr=False, compare=False
    )

    def __post_init__(self) -> None:
        extra = max(self.collapse_repeats_from - 1, 1)
        object.__setattr__(self, "_repeats", re.compile(rf"([a-z])\1{{{extra},}}"))
        grouped: dict[str, list[tuple[str, str]]] = {}
        for pair in self.aliases:
            grouped.setdefault(pair[0][0], []).append(pair)
        object.__setattr__(self, "_by_initial", {k: tuple(v) for k, v in grouped.items()})

    @classmethod
    def build(
        cls,
        *,
        collapse_repeats_from: int,
        aliases: Mapping[str, str],
        fuzzy_min_length: int,
        fuzzy_stems: Iterable[str],
        fuzzy_ignore: Iterable[str],
    ) -> "Normalizer":
        base = cls(collapse_repeats_from=collapse_repeats_from)

        def clean(value: str) -> str:
            return base._repeats.sub(r"\1", fold(value))

        pairs = sorted(
            {(clean(k), clean(v)) for k, v in aliases.items() if clean(k) and clean(k) != clean(v)},
            key=lambda pair: (-len(pair[0]), pair[0]),
        )
        return cls(
            collapse_repeats_from=collapse_repeats_from,
            aliases=tuple(pairs),
            fuzzy_min_length=fuzzy_min_length,
            fuzzy_stems=tuple(clean(s) for s in fuzzy_stems),
            fuzzy_ignore=tuple(clean(s) for s in fuzzy_ignore),
        )

    def _alias(self, token: str) -> str:
        for variant, canonical in self._by_initial.get(token[:1], ()):
            if token.startswith(variant):
                if token.startswith(canonical):
                    return token
                return canonical + token[len(variant) :]
        return token

    def _fuzzy(self, token: str) -> str:
        if len(token) < self.fuzzy_min_length - 1:
            return token
        if any(token.startswith(stem) for stem in self.fuzzy_stems):
            return token
        if any(token.startswith(word) for word in self.fuzzy_ignore):
            return token
        for stem in self.fuzzy_stems:
            if len(stem) < self.fuzzy_min_length or token[0] != stem[0]:
                continue
            for size in (len(stem), len(stem) - 1, len(stem) + 1):
                if size <= len(token) and _within_one_edit(token[:size], stem):
                    return stem + token[size:]
        return token

    def token(self, raw: str, *, fuzzy: bool = True) -> str:
        token = self._repeats.sub(r"\1", raw)
        token = self._alias(token)
        return self._fuzzy(token) if fuzzy else token

    def tokens(self, text: str) -> tuple[str, ...]:
        return tuple(self.token(part) for part in fold(text).split())

    def term(self, text: str) -> tuple[str, ...]:
        return tuple(self.token(part, fuzzy=False) for part in fold(text).split())
