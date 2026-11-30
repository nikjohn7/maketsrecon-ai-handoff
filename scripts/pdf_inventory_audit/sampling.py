"""Source-input-only sampling design for the Task 16 page audit."""

from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence
from fractions import Fraction
from hashlib import sha256
from heapq import heapify, heappop, heappush
from math import ceil, isfinite
from random import Random
import sys
from typing import Any

SCHEMA_VERSION = 1
SEED_LABEL = "marketsrecon-task16-page-audit-v1"
SEED = int.from_bytes(sha256(SEED_LABEL.encode("ascii")).digest()[:6], "big")
ORIGINS = ("original_pdf", "saved_html_render")
RISK_STRATA = (
    "flagged",
    "shadow_addition",
    "excluded",
    "raster_10_to_under_25_percent",
    "raster_above_0_to_under_10_percent",
    "low_signal",
)
CENSUS_LIMIT = 10
SHADOW_FRACTION_MULTIPLIER = 2
TARGET_MISS_PREVALENCE = Fraction(1, 100)
ALPHA = Fraction(1, 20)
FLAGGED_MARGIN = 0.10
FLAGGED_Z = 1.959963984540054


def _risk_stratum(page: Mapping[str, Any]) -> str:
    flagged = page["flagged"]
    shadow = page["shadow_addition"]
    excluded = page["excluded"]
    area = page["image_area"]
    if type(flagged) is not bool or type(shadow) is not bool:
        raise ValueError("Inventory and shadow flags must be boolean")
    if excluded not in ("", "boilerplate", "sparse"):
        raise ValueError("Unknown production inventory exclusion")
    if type(area) not in (int, float) or not isfinite(area) or not 0 <= area <= 1:
        raise ValueError("Raster area must be a finite fraction in [0, 1]")
    if flagged and excluded:
        raise ValueError("Inventory flag conflicts with a production exclusion")
    if shadow != (not flagged and excluded != "boilerplate" and area >= 0.25):
        raise ValueError("Shadow flag conflicts with the fixed Task 16 shadow rule")
    if flagged:
        return "flagged"
    if shadow:
        return "shadow_addition"
    if excluded:
        return "excluded"
    if area >= 0.10:
        return "raster_10_to_under_25_percent"
    if area > 0:
        return "raster_above_0_to_under_10_percent"
    return "low_signal"


def _worst_case_no_detection(sizes: Sequence[tuple[int, int]], misses: int) -> Fraction:
    """Maximize P(no detection) over distributions of a fixed number of misses."""
    # For each additional miss in a stratum, multiply its no-hit probability
    # by (N - n - j) / (N - j), where j misses were already assigned there.
    # Each stratum's factors descend, so the largest remaining factor is optimal.
    queue = [
        (-Fraction(population - draws, population), index, population, population - draws)
        for index, (population, draws) in enumerate(sizes)
        if draws < population
    ]
    heapify(queue)
    probability = Fraction(1)
    for _ in range(misses):
        if not queue:
            return Fraction(0)
        negative_factor, index, remaining, unsampled = heappop(queue)
        probability *= -negative_factor
        if unsampled > 1:
            next_factor = Fraction(unsampled - 1, remaining - 1)
            heappush(queue, (-next_factor, index, remaining - 1, unsampled - 1))
    return probability


def _first_true(low: int, high: int, predicate: Callable[[int], bool]) -> int:
    """Find the first integer satisfying a monotone predicate in an inclusive range."""
    while low < high:
        middle = (low + high) // 2
        if predicate(middle):
            high = middle
        else:
            low = middle + 1
    return low


def _negative_allocation(
    populations: Mapping[tuple[str, str], int],
) -> tuple[dict[tuple[str, str], int], dict[str, Any]]:
    total = sum(populations.values())
    if not total:
        return {}, {
            "population_size": 0,
            "sample_size": 0,
            "common_sampling_fraction": None,
            "target_miss_count": 0,
            "worst_case_detection_at_target": None,
            "worst_case_detection_for_one_miss": None,
            "zero_miss_upper_count_95": None,
            "zero_miss_upper_prevalence_95": None,
        }

    target_misses = ceil(TARGET_MISS_PREVALENCE * total)

    def allocation(grid_point: int) -> dict[tuple[str, str], int]:
        draws = {}
        for key, population in populations.items():
            if population <= CENSUS_LIMIT:
                draws[key] = population
                continue
            multiplier = SHADOW_FRACTION_MULTIPLIER if key[1] == "shadow_addition" else 1
            fraction = Fraction(grid_point * multiplier, total)
            draws[key] = min(population, ceil(population * fraction))
        return draws

    def sizes(draws: Mapping[tuple[str, str], int]) -> list[tuple[int, int]]:
        return [(population, draws[key]) for key, population in populations.items()]

    grid_point = _first_true(
        1,
        total,
        lambda point: _worst_case_no_detection(sizes(allocation(point)), target_misses) <= ALPHA,
    )
    draws = allocation(grid_point)
    stratum_sizes = sizes(draws)
    first_rejected_count = _first_true(
        1,
        total,
        lambda misses: _worst_case_no_detection(stratum_sizes, misses) <= ALPHA,
    )
    zero_upper_count = first_rejected_count - 1
    return draws, {
        "population_size": total,
        "sample_size": sum(draws.values()),
        "common_sampling_fraction": {"numerator": grid_point, "denominator": total},
        "target_miss_count": target_misses,
        "worst_case_detection_at_target": float(
            1 - _worst_case_no_detection(stratum_sizes, target_misses)
        ),
        "worst_case_detection_for_one_miss": float(
            1 - _worst_case_no_detection(stratum_sizes, 1)
        ),
        "zero_miss_upper_count_95": zero_upper_count,
        "zero_miss_upper_prevalence_95": zero_upper_count / total,
    }


def _flagged_sample_size(population: int) -> int:
    if population <= CENSUS_LIMIT:
        return population
    scale = FLAGGED_Z**2 / 4
    return ceil(population * scale / ((population - 1) * FLAGGED_MARGIN**2 + scale))


def build_sampling_design(pages: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Return frozen stratified allocations and every page's sampling metadata."""
    grouped: dict[tuple[str, str], list[str]] = defaultdict(list)
    page_ids: set[str] = set()
    for page in pages:
        page_id, origin = page["page_id"], page["origin"]
        if not isinstance(page_id, str) or not page_id or page_id in page_ids:
            raise ValueError("Sampling requires unique nonempty string page identifiers")
        if origin not in ORIGINS:
            raise ValueError("Unknown PDF input origin")
        page_ids.add(page_id)
        grouped[(origin, _risk_stratum(page))].append(page_id)

    populations = {
        (origin, risk): len(grouped.get((origin, risk), []))
        for origin in ORIGINS
        for risk in RISK_STRATA
    }
    negative_draws, detection = _negative_allocation(
        {key: size for key, size in populations.items() if key[1] != "flagged" and size > 0}
    )
    strata = []
    assignments = []
    for (origin, risk), population in populations.items():
        stratum = f"{origin}:{risk}"
        draws = (
            _flagged_sample_size(population)
            if risk == "flagged"
            else negative_draws.get((origin, risk), 0)
        )
        probability = {"numerator": draws, "denominator": population} if population else None
        strata.append(
            {
                "stratum": stratum,
                "origin": origin,
                "risk": risk,
                "population_size": population,
                "sample_size": draws,
                "inclusion_probability": probability,
            }
        )
        if not population:
            continue
        stratum_seed = sha256(f"{SEED}:{stratum}".encode("ascii")).digest()
        ordered = sorted(grouped[(origin, risk)])
        sample = set(Random(stratum_seed).sample(ordered, draws))
        assignments.extend(
            {
                "page_id": page_id,
                "stratum": stratum,
                "inclusion_probability": probability.copy(),
                "sampled": page_id in sample,
            }
            for page_id in ordered
        )

    return {
        "schema_version": SCHEMA_VERSION,
        "method": "independent stratified simple random sampling without replacement",
        "seed": SEED,
        "seed_label": SEED_LABEL,
        "rng": "Python random.Random.sample with SHA-256(str(seed) + ':' + stratum) as bytes seed",
        "python_version": sys.version.split()[0],
        "criteria": {
            "full_review_max_stratum_size": CENSUS_LIMIT,
            "shadow_fraction_multiplier": SHADOW_FRACTION_MULTIPLIER,
            "negative_miss_prevalence": float(TARGET_MISS_PREVALENCE),
            "minimum_worst_case_detection": float(1 - ALPHA),
            "flagged_nominal_confidence": float(1 - ALPHA),
            "flagged_planning_margin_pp": round(FLAGGED_MARGIN * 100),
        },
        "population_size": len(assignments),
        "sample_size": sum(stratum["sample_size"] for stratum in strata),
        "negative_page_detection": detection,
        "strata": strata,
        "pages": sorted(assignments, key=lambda page: page["page_id"]),
    }
