"""LCSC price and stock lookup via the official LCSC Open API. Not pure: does network I/O.

Owner B. Called from builder/agent.py after core.run; core.py stays pure.

Confirmed from the LCSC docs (read 2026-12-12):
- https://www.lcsc.com/docs/openapi/index.html ("Item Details API", OpenAPI 3.0 spec embedded
  in the page): GET https://ips.lcsc.com/rest/wmsc2agent/product/info/{product_number}
  with query params key, nonce ("16-bit random string"), signature, timestamp and optional
  currency (USD, CNY, EUR, HKD; default is the account currency). The response envelope is
  {code, message, success, result}; result (AgentProductPO) has `number` (LCSC part#),
  `quantity` ("Stock"), `moq`, and `prices`: a list of {currency, min_qty, max_qty, price}.
- https://www.lcsc.com/docs/index.html: signature = sha1("key=xxx&nonce=xxx&secret=xxxx&
  timestamp=xxx") as a 40-char hex string; the secret is never sent as a parameter; a
  timestamp older than 60 s is refused (sample value 1524662065, i.e. Unix seconds).
  Errors: 403 IP not whitelisted, 429 too many requests per minute, 430 daily quota.
Terms (https://www.lcsc.com/agent): on-demand lookups only, no bulk capture; credit LCSC
as the source. Limits: 1000 calls/day, 200/min, hence the in-process cache below.

Anything not confirmed by the docs is marked `# UNVERIFIED:` and handled defensively:
any doubt returns None, which leaves price/stock as null (never invent data).
We have no credentials yet; tests inject `fetch` and never touch the network.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import secrets
import string
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass

from shared.schemas import BomLine

BASE_URL = "https://ips.lcsc.com/rest/wmsc2agent/product/info/"
CURRENCY = "USD"  # PcbPart.unit_price_usd is USD, so we always ask for USD.
TIMEOUT_S = 10.0
CACHE_TTL_S = 600.0
NONCE_LEN = 16
_C_NUMBER = re.compile(r"^C\d+$")

Fetcher = Callable[[str, float], bytes]


@dataclass(frozen=True)
class PartPrice:
    unit_price_usd: float | None
    stock: int | None


class FetchError(Exception):
    """Any transport failure: HTTP error status, timeout, connection error."""


def urllib_fetch(url: str, timeout: float) -> bytes:
    """Default fetcher. Raises FetchError on HTTP errors and timeouts."""
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:  # noqa: S310 (fixed https host)
            return resp.read()
    except urllib.error.HTTPError as e:
        raise FetchError(f"HTTP {e.code}") from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise FetchError(type(e).__name__) from None


def sign(key: str, nonce: str, secret: str, timestamp: str) -> str:
    """sha1("key=..&nonce=..&secret=..&timestamp=..") hex, per https://www.lcsc.com/docs/index.html."""
    raw = f"key={key}&nonce={nonce}&secret={secret}&timestamp={timestamp}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()  # noqa: S324 (LCSC's required recipe)


def make_nonce() -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(NONCE_LEN))


def build_url(lcsc: str, key: str, secret: str, *, nonce: str, timestamp: str) -> str:
    """Signed request URL. Contains the signature: never log it."""
    # UNVERIFIED: the spec lists product_number both in the path template and as a query
    # param; we put it in the path, as the endpoint template shows.
    query = urllib.parse.urlencode(
        {
            "key": key,
            "nonce": nonce,
            "timestamp": timestamp,
            "signature": sign(key, nonce, secret, timestamp),
            "currency": CURRENCY,
        }
    )
    return f"{BASE_URL}{urllib.parse.quote(lcsc)}?{query}"


def _credentials() -> tuple[str, str] | None:
    key = os.environ.get("LCSC_API_KEY", "").strip()
    secret = os.environ.get("LCSC_API_SECRET", "").strip()
    return (key, secret) if key and secret else None


def parse_product(body: bytes, lcsc: str) -> PartPrice | None:
    """Price for the lowest quantity tier (in USD) and stock, or None if anything is off."""
    try:
        data = json.loads(body)
    except (ValueError, TypeError):  # bad JSON, bad UTF-8, or not bytes/str at all
        return None
    if not isinstance(data, dict) or data.get("success") is not True:
        return None
    result = data.get("result")
    if not isinstance(result, dict):
        return None
    # Guard against the API answering for a different part.
    number = result.get("number")
    if number is not None and number != lcsc:
        return None

    stock = result.get("quantity")
    if isinstance(stock, bool) or not isinstance(stock, int) or stock < 0:
        stock = None

    price = None
    tiers = result.get("prices")
    if isinstance(tiers, list):
        valid = [
            t
            for t in tiers
            if isinstance(t, dict)
            and isinstance(t.get("min_qty"), int)
            and isinstance(t.get("price"), int | float)
            and not isinstance(t.get("price"), bool)
            and math.isfinite(t["price"])
            and t["price"] >= 0
            # UNVERIFIED: tiers are assumed to be in the requested currency when the
            # per-tier `currency` field is absent.
            and t.get("currency", CURRENCY) == CURRENCY
        ]
        if valid:
            # Lowest min_qty tier = the single-unit (or MOQ) list price.
            price = float(min(valid, key=lambda t: t["min_qty"])["price"])

    if price is None and stock is None:
        return None
    return PartPrice(unit_price_usd=price, stock=stock)


_cache: dict[str, tuple[float, PartPrice | None]] = {}


def clear_cache() -> None:
    _cache.clear()


def lookup(
    lcsc: str,
    *,
    fetch: Fetcher = urllib_fetch,
    now: Callable[[], float] = time.time,
    nonce: Callable[[], str] = make_nonce,
) -> PartPrice | None:
    """Live LCSC price/stock for one C-number, or None (unknown: keep nulls).

    Never raises: any failure means "unknown". `fetch`, `now` and `nonce` are injectable
    for tests.
    """
    if not isinstance(lcsc, str) or not _C_NUMBER.match(lcsc):
        return None  # C_TODO or malformed
    creds = _credentials()
    if creds is None:
        return None
    t = now()
    hit = _cache.get(lcsc)
    if hit is not None and t - hit[0] < CACHE_TTL_S:
        return hit[1]

    key, secret = creds
    try:
        url = build_url(lcsc, key, secret, nonce=nonce(), timestamp=str(int(t)))
        body = fetch(url, TIMEOUT_S)
    except Exception:  # noqa: BLE001 (any transport failure means "unknown")
        # Never put the exception or URL in a log: the URL carries the key and signature.
        return None  # not cached: a transient error (429, timeout) may clear up
    try:
        result = parse_product(body, lcsc)
    except Exception:  # noqa: BLE001 (defensive: a surprising body must not reach the agent)
        result = None
    _cache[lcsc] = (t, result)
    return result


def enrich_bom(bom: list[BomLine], **kw) -> list[BomLine]:
    """Copy of `bom` with LCSC price/stock filled where LCSC returned a price (source LIVE).

    Lines without a real C-number, whose lookup returns None, or whose answer has no
    usable USD price (stock only) are returned unchanged, so a LIVE line always has a price.
    `kw` is passed to `lookup` (fetch=, now=, nonce=) for tests.
    """
    out = []
    for line in bom:
        found = lookup(line.pcb.lcsc, **kw)
        if found is None or found.unit_price_usd is None:
            out.append(line)
            continue
        pcb = line.pcb.model_copy(
            update={"unit_price_usd": found.unit_price_usd, "stock": found.stock}
        )
        out.append(line.model_copy(update={"pcb": pcb, "source": "LIVE"}))
    return out


def priced_count(bom: list[BomLine]) -> int:
    """Lines priced by LCSC (source LIVE with a price)."""
    return sum(1 for b in bom if b.source == "LIVE" and b.pcb.unit_price_usd is not None)
