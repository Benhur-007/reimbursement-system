"""Local OCR adapter. Only a server-configured executable and model can run."""

import json
import re
import subprocess
from collections import defaultdict
from dataclasses import dataclass

from django.conf import settings

AMOUNT = re.compile(
    r"(sub\s*total|tax|gst|hst|grand total|total|amount due)\s*:?\s*\$?\s*([0-9]{1,17}\.\d{2})",
    re.I,
)
DATE = re.compile(r"(?:date\s*:?\s*)?(\d{4}[-/]\d{2}[-/]\d{2})", re.I)


MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
MONTH_DATE = re.compile(r"([a-zA-Z]{3}) (\d{1,2}), (\d{4})")


def parse_pages(pages, categories, *, unreadable=None):
    """Accept literal data only. Never sum pages or pick between conflicting values."""
    combined = defaultdict(set)
    split_tax = False
    for position, page in enumerate(pages):
        found = defaultdict(set)
        if not isinstance(page, list) or any(
            not isinstance(line, str) or len(line) > 500 for line in page
        ):
            raise ValueError
        lines = [line.strip() for line in page if line.strip()]
        for index, line in enumerate(lines):
            # A GST line alone is incomplete if a separate PST also appears.
            if re.search(r"\bPST\b", line, re.I):
                split_tax = True
            if match := DATE.fullmatch(line):
                found["date"].add(match[1].replace("/", "-"))
            elif (match := MONTH_DATE.fullmatch(line)) and match[1].lower() in MONTHS:
                month = MONTHS.index(match[1].lower()) + 1
                found["date"].add(f"{match[3]}-{month:02d}-{int(match[2]):02d}")
            elif match := AMOUNT.fullmatch(line):
                label = match[1].lower()
                key = (
                    "subtotal"
                    if label.startswith("sub")
                    else "tax"
                    if label in ("tax", "gst", "hst")
                    else "total"
                )
                found[key].add(match[2])
            elif (
                index == 0
                and re.fullmatch(r"[\w &.'’-]{2,100}", line)
                and any(c.isalpha() for c in line)
            ):
                found["merchant"].add(line)
            for pk, name in categories.items():
                if name.casefold() == line.casefold():
                    found["category"].add(str(pk))
        # Ignore headings alone. Preserve conflicts and split tax across pages.
        evidence = {"date", "subtotal", "tax", "total"} & found.keys()
        if unreadable is not None and not any(len(found[key]) == 1 for key in evidence):
            unreadable.append(position)
        if evidence:
            for key, values in found.items():
                combined[key].update(values)
    if split_tax:
        combined.pop("tax", None)
    if not ({"date", "subtotal", "tax", "total"} & combined.keys()):
        return {}
    return {key: next(iter(options)) for key, options in combined.items() if len(options) == 1}


@dataclass(frozen=True)
class Recognition:
    fields: dict[str, str]
    unreadable: tuple[int, ...]


def apple_vision(images, categories, model):
    # Length framing keeps image data off disk, out of argv and separate from options.
    payload = b"".join(len(data).to_bytes(4, "big") + data for data in images)
    try:
        completed = subprocess.run(
            [settings.RECEIPT_EXECUTABLE, model],
            input=payload,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env={},
            timeout=15,
            check=True,
        )
    except subprocess.TimeoutExpired as error:
        raise TimeoutError from error
    except subprocess.CalledProcessError as error:
        raise RuntimeError from error
    if len(completed.stdout) > 256_000:
        raise ValueError
    try:
        pages = json.loads(completed.stdout)
    except RecursionError as error:
        raise ValueError from error
    if not isinstance(pages, list) or len(pages) != len(images):
        raise ValueError
    unreadable = []
    fields = parse_pages(pages, categories, unreadable=unreadable)
    return Recognition(fields, tuple(unreadable))
