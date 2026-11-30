"""Select bounded, located excerpts from captured source text for the checker."""

from __future__ import annotations

import re

from marketsrecon.confidence import EVIDENCE_CONTEXT_CHAR_CAP, normalize_quote_text
from marketsrecon.confidence import _paragraphs as paragraph_bounds
from marketsrecon.schemas import CandidateCall


_TEXT_CHUNK = re.compile(r"char:(\d+)-(\d+)")
_ASSET_WORD = re.compile(r"[^\W_]+")
_OTHER_PASSAGE_CHAR_CAP = 600


def _normalized_location(text: str, quote: str, start: int, end: int) -> tuple[int, int] | None:
    """Narrow a normalized match to the source offsets without emitting normalized text."""
    low, high = start, end
    while low < high:
        middle = (low + high) // 2
        if quote in normalize_quote_text(text[start:middle]):
            high = middle
        else:
            low = middle + 1
    match_end = low
    low, high = start, match_end
    while low < high:
        middle = (low + high + 1) // 2
        if quote in normalize_quote_text(text[middle:match_end]):
            low = middle
        else:
            high = middle - 1
    if quote in normalize_quote_text(text[low:match_end]):
        return low, match_end
    return None


def _locate_spans(
    text: str, spans: tuple[str, ...], start: int, end: int
) -> list[tuple[int, int]]:
    """Locate the proposed spans in order without substituting text from elsewhere."""
    cursor = start
    matches = []
    for raw_span in spans:
        span = raw_span.strip()
        if not span:
            return []
        position = text.find(span, cursor, end)
        if position >= 0:
            cursor = position + len(span)
        else:
            normalized = normalize_quote_text(span)
            if not normalized or normalized not in normalize_quote_text(text[cursor:end]):
                return []
            located = _normalized_location(text, normalized, cursor, end)
            if located is None:
                return []
            position, cursor = located
        matches.append((position, cursor))
    return matches


def _window(
    paragraphs: list[tuple[int, int]], start: int, end: int, cap: int
) -> tuple[int, int]:
    first = next(i for i, bounds in enumerate(paragraphs) if bounds[1] >= start)
    last = next(i for i, bounds in enumerate(paragraphs) if bounds[1] >= end)
    left = paragraphs[max(0, first - 1)][0]
    right = paragraphs[min(len(paragraphs) - 1, last + 1)][1]
    cap = max(cap, end - start)
    if right - left <= cap:
        return left, right
    padding = max(0, (cap - (end - start)) // 2)
    left = max(left, min(start - padding, right - cap))
    return left, left + cap


def _asset_pattern(candidate: CandidateCall) -> re.Pattern[str] | None:
    """Match either proposed asset label by words, independent of its proposed view."""
    names = [candidate.sub_asset_raw, candidate.sub_asset_class]
    phrases = {
        r"[^\w]+".join(re.escape(word) for word in _ASSET_WORD.findall(name))
        for name in names
    } - {""}
    if not phrases:
        return None
    alternatives = "|".join(sorted(phrases, key=lambda phrase: (-len(phrase), phrase)))
    return re.compile(rf"(?<!\w)(?:{alternatives})(?!\w)", re.I)


def _related_passages(
    text: str,
    paragraphs: list[tuple[int, int]],
    excluded: list[tuple[int, int]],
    asset: re.Pattern[str] | None,
):
    if asset is None:
        return
    excluded = sorted(excluded)
    for start, end in paragraphs:
        for left, right in _uncovered(start, end, excluded):
            last_end = left
            for match in asset.finditer(text, left, right):
                if match.start() < last_end:
                    continue
                window_start = max(
                    last_end, min(match.start() - _OTHER_PASSAGE_CHAR_CAP // 2, right - _OTHER_PASSAGE_CHAR_CAP)
                )
                last_end = min(right, window_start + _OTHER_PASSAGE_CHAR_CAP)
                yield window_start, last_end


def _uncovered(start: int, end: int, excluded: list[tuple[int, int]]):
    cursor = start
    for left, right in excluded:
        if left >= end:
            break
        if cursor < left:
            yield cursor, left
        cursor = max(cursor, right)
    if cursor < end:
        yield cursor, end


def _local_passages(
    paragraphs: list[tuple[int, int]], matches: list[tuple[int, int]]
) -> list[tuple[int, int]]:
    if not matches:
        return []
    allowance = EVIDENCE_CONTEXT_CHAR_CAP // len(matches)
    return list(dict.fromkeys(_window(paragraphs, start, end, allowance) for start, end in matches))


def _sample_related(passages: list, limit: int) -> list:
    """Spread a bounded selection over the matching passages in source order."""
    if limit <= 0:
        return []
    if len(passages) <= limit:
        return passages
    if limit == 1:
        return [passages[len(passages) // 2]]
    return [passages[i * (len(passages) - 1) // (limit - 1)] for i in range(limit)]


def text_passages(
    candidate: CandidateCall,
    snapshot: str,
    paragraphs: list[tuple[int, int]],
    *,
    related_limit: int,
) -> tuple[list[dict[str, str]], bool]:
    """Locate the quote in its analyzed chunk and select nearby and same-asset text."""
    start, end = candidate.chunk_char_start, candidate.chunk_char_end
    if start is None or end is None:
        chunk = _TEXT_CHUNK.fullmatch(candidate.chunk_id)
        if chunk is None:
            return [], False
        start, end = map(int, chunk.groups())
        end = min(end, len(snapshot))
    if not 0 <= start < end <= len(snapshot):
        return [], False
    matches = _locate_spans(snapshot, candidate.evidence_spans, start, end)
    windows = _local_passages(paragraphs, matches)
    if not windows:
        windows = [(start, min(end, start + EVIDENCE_CONTEXT_CHAR_CAP))]
    local = [(max(left, start), min(right, end)) for left, right in windows]
    leftmost = min(left for left, _ in windows)
    rightmost = max(right for _, right in windows)
    adjacent = []
    if leftmost < start:
        adjacent.append((leftmost, start))
    if end < rightmost:
        adjacent.append((end, rightmost))
    matches_elsewhere = list(_related_passages(snapshot, paragraphs, windows, _asset_pattern(candidate)))
    related = adjacent + _sample_related(matches_elsewhere, related_limit - len(adjacent))
    located = [
        {"locator": f"char:{left}-{right}", "text": snapshot[left:right], "role": role}
        for left, right, role in sorted(set(
            [(left, right, "primary") for left, right in local]
            + [(left, right, "related") for left, right in related]
        ))
    ]
    return located, bool(matches)


def _passage_position(passage: dict[str, str]) -> tuple[int, int, int, int]:
    """Sort key: text offsets first, then physical PDF pages; primary before related."""
    role = 0 if passage["role"] == "primary" else 1
    chunk = _TEXT_CHUNK.fullmatch(passage["locator"])
    if chunk is not None:
        return 0, int(chunk.group(1)), int(chunk.group(2)), role
    return 1, int(passage["locator"].removeprefix("p.").strip()), 0, role


def _covered(passage: dict[str, str], other: dict[str, str]) -> bool:
    """Whether `other` already shows all of `passage`. A partial overlap still
    adds text, which may be the very sentence that matters."""
    first, second = _TEXT_CHUNK.fullmatch(passage["locator"]), _TEXT_CHUNK.fullmatch(other["locator"])
    if first is not None and second is not None:
        return int(second.group(1)) <= int(first.group(1)) and int(first.group(2)) <= int(second.group(2))
    if first is None and second is None and passage["locator"] == other["locator"]:
        return passage["text"] in other["text"]
    return False


def _touches(passage: dict[str, str], primary: dict[str, str]) -> bool:
    first, second = _TEXT_CHUNK.fullmatch(passage["locator"]), _TEXT_CHUNK.fullmatch(primary["locator"])
    if first is None or second is None:
        return False
    return first.group(2) == second.group(1) or first.group(1) == second.group(2)


def with_peer_passages(
    passages: list[dict[str, str]],
    peers: list[dict[str, str]],
    *,
    related_limit: int,
    excluded_locators: frozenset[str] = frozenset(),
) -> list[dict[str, str]]:
    """Put other located evidence for the same leaf ahead of word matches.

    `peers` are the located primary passages of the source's other proposed
    calls on this leaf, as verbatim source text. Only their text and location
    are passed on, never the other calls' views, so the checker still judges
    what the source says. Text continuing a primary passage across its chunk
    edge stays first; peers then fill the related allowance before the
    word-matched passages, which keep their original order.
    """
    kept = [passage for passage in passages if passage["role"] == "primary"]
    others = [passage for passage in passages if passage["role"] == "related"]
    adjacent = [passage for passage in others if any(_touches(passage, primary) for primary in kept)]
    related: list[dict[str, str]] = []
    for passage in [*adjacent, *peers, *(p for p in others if p not in adjacent)]:
        if len(related) >= related_limit:
            break
        if passage["locator"] in excluded_locators:
            continue
        if any(_covered(passage, other) for other in (*kept, *related)):
            continue
        related.append({"locator": passage["locator"], "text": passage["text"], "role": "related"})
    return sorted([*kept, *related], key=_passage_position)


def _pdf_quote_spans(
    candidate: CandidateCall,
    page_texts: dict[int, str],
    cited_pages: tuple[int, ...],
) -> list[tuple[int, int, int]]:
    local: list[tuple[int, int, int]] = []
    # Match an elided quote's spans in source order, even when they cross pages.
    match_pages = sorted(cited_pages)
    cursor = 0
    for span in candidate.evidence_spans:
        while match_pages:
            page = match_pages[0]
            text = page_texts.get(page, "")
            matches = _locate_spans(text, (span,), cursor, len(text))
            if matches:
                start, cursor = matches[0]
                local.append((page, start, cursor))
                break
            match_pages.pop(0)
            cursor = 0
        else:
            return []
    return local


def pdf_passages(
    candidate: CandidateCall,
    page_texts: dict[int, str],
    cited_pages: tuple[int, ...],
    *,
    related_limit: int,
) -> tuple[list[dict[str, str]], bool]:
    """Locate proposed prose on cited pages and include other scoped clean excerpts."""
    local = _pdf_quote_spans(candidate, page_texts, cited_pages)
    indexed = {page: paragraph_bounds(text) for page, text in page_texts.items()}
    allowance = EVIDENCE_CONTEXT_CHAR_CAP // max(1, len(local))
    windows = list(dict.fromkeys(
        (page, *_window(indexed[page], start, end, allowance)) for page, start, end in local
    ))
    asset = _asset_pattern(candidate)
    related = []
    for page, paragraphs in sorted(indexed.items()):
        # Text from a cited page without a located primary is not a substitute
        # for the original page image requested for that citation.
        if not local and page in candidate.cited_pages:
            continue
        excluded = [(left, right) for p, left, right in windows if p == page]
        for left, right in _related_passages(page_texts[page], paragraphs, excluded, asset):
            related.append((page, left, right, "related"))
    passages = [(page, left, right, "primary") for page, left, right in windows]
    passages += _sample_related(related, related_limit)
    return [
        {"locator": f"p. {page}", "text": page_texts[page][left:right], "role": role}
        for page, left, right, role in sorted(passages)
    ], bool(local)
