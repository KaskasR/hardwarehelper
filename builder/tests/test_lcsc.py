"""LCSC client tests. No network: every test injects `fetch`.

All keys, secrets, part data and prices below are SYNTHETIC test values, not real LCSC data.
"""

from __future__ import annotations

import hashlib
import json
import urllib.error
import urllib.parse

import pytest

from builder import lcsc
from builder.agent import with_lcsc_credit
from builder.core import make_quote
from shared.schemas import BomLine, PcbPart, PrototypePart

SYNTHETIC_KEY = "synthetic-test-key"
SYNTHETIC_SECRET = "synthetic-test-secret"
SYNTHETIC_C = "C1234567"  # SYNTHETIC C-number, not a real part

# SYNTHETIC, shaped after https://www.lcsc.com/docs/openapi/index.html
# (AgentRspPO<AgentProductPO> / AgentProductPricePO). Numbers are made up.
SYNTHETIC_RESPONSE = {
    "code": 200,
    "message": "",
    "success": True,
    "result": {
        "number": SYNTHETIC_C,
        "mpn": "SYNTHETIC-MPN",
        "quantity": 4321,
        "moq": 1,
        "prices": [
            {"currency": "USD", "min_qty": 10, "max_qty": 99, "price": 0.5},
            {"currency": "USD", "min_qty": 1, "max_qty": 9, "price": 0.75},
            {"currency": "USD", "min_qty": 100, "max_qty": 999, "price": 0.4},
        ],
    },
}


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    lcsc.clear_cache()
    monkeypatch.delenv("LCSC_API_KEY", raising=False)
    monkeypatch.delenv("LCSC_API_SECRET", raising=False)
    yield
    lcsc.clear_cache()


@pytest.fixture
def creds(monkeypatch):
    monkeypatch.setenv("LCSC_API_KEY", SYNTHETIC_KEY)
    monkeypatch.setenv("LCSC_API_SECRET", SYNTHETIC_SECRET)


class Recorder:
    def __init__(self, body: bytes | None = None, exc: Exception | None = None):
        self.body, self.exc, self.urls = body, exc, []

    def __call__(self, url: str, timeout: float) -> bytes:
        self.urls.append(url)
        if self.exc is not None:
            raise self.exc
        return self.body


def ok_fetch(payload=SYNTHETIC_RESPONSE) -> Recorder:
    return Recorder(body=json.dumps(payload).encode())


def never_fetch() -> Recorder:
    """Records calls; lookup swallows fetch exceptions, so tests assert on .urls instead."""
    return Recorder(body=json.dumps(SYNTHETIC_RESPONSE).encode())


def test_signature_recipe():
    raw = (
        f"key={SYNTHETIC_KEY}&nonce=abcdefgh12345678&secret={SYNTHETIC_SECRET}&timestamp=1524662065"
    )
    expected = hashlib.sha1(raw.encode()).hexdigest()
    got = lcsc.sign(SYNTHETIC_KEY, "abcdefgh12345678", SYNTHETIC_SECRET, "1524662065")
    assert got == expected
    assert len(got) == 40


def test_url_has_signed_params_and_no_secret():
    url = lcsc.build_url(
        SYNTHETIC_C, SYNTHETIC_KEY, SYNTHETIC_SECRET, nonce="abcdefgh12345678", timestamp="100"
    )
    parsed = urllib.parse.urlparse(url)
    assert parsed.netloc == "ips.lcsc.com"
    assert parsed.path == f"/rest/wmsc2agent/product/info/{SYNTHETIC_C}"
    q = urllib.parse.parse_qs(parsed.query)
    assert q["key"] == [SYNTHETIC_KEY]
    assert q["currency"] == ["USD"]
    assert q["signature"] == [lcsc.sign(SYNTHETIC_KEY, "abcdefgh12345678", SYNTHETIC_SECRET, "100")]
    assert SYNTHETIC_SECRET not in url


def test_nonce_is_16_chars_and_random():
    a, b = lcsc.make_nonce(), lcsc.make_nonce()
    assert len(a) == 16 and a.isalnum() and a != b


def test_no_credentials_returns_none_without_fetch():
    fetch = never_fetch()
    assert lcsc.lookup(SYNTHETIC_C, fetch=fetch) is None
    assert fetch.urls == []


@pytest.mark.parametrize("bad", ["C_TODO", "", "c123", "C", "C12a", "1234", "C123/../x"])
def test_bad_c_number_returns_none_without_fetch(creds, bad):
    fetch = never_fetch()
    assert lcsc.lookup(bad, fetch=fetch) is None
    assert fetch.urls == []


@pytest.mark.parametrize(
    "exc", [lcsc.FetchError("HTTP 403"), lcsc.FetchError("HTTP 429"), TimeoutError()]
)
def test_transport_errors_return_none(creds, exc):
    assert lcsc.lookup(SYNTHETIC_C, fetch=Recorder(exc=exc)) is None


@pytest.mark.parametrize(
    "body",
    [
        b"not json",
        b"[]",
        json.dumps({"success": False, "code": 5002, "message": "x"}).encode(),
        json.dumps({"success": True, "result": None}).encode(),
        json.dumps({"success": True, "result": {"number": SYNTHETIC_C}}).encode(),
        json.dumps({"success": True, "result": {"number": "C999", "quantity": 5}}).encode(),
    ],
)
def test_bad_or_incomplete_bodies_return_none(creds, body):
    assert lcsc.lookup(SYNTHETIC_C, fetch=Recorder(body=body)) is None


def test_synthetic_response_gives_qty1_price_and_stock(creds):
    fetch = ok_fetch()
    got = lcsc.lookup(SYNTHETIC_C, fetch=fetch, now=lambda: 1000.0)
    assert got == lcsc.PartPrice(unit_price_usd=0.75, stock=4321)
    assert fetch.urls[0].split("?")[0].endswith(SYNTHETIC_C)
    assert "timestamp=1000" in fetch.urls[0]


def test_non_usd_tiers_are_ignored(creds):
    payload = json.loads(json.dumps(SYNTHETIC_RESPONSE))
    for t in payload["result"]["prices"]:
        t["currency"] = "CNY"
    got = lcsc.lookup(SYNTHETIC_C, fetch=ok_fetch(payload))
    assert got == lcsc.PartPrice(unit_price_usd=None, stock=4321)


def test_cache_prevents_second_fetch_until_ttl(creds):
    fetch = ok_fetch()
    t = [1000.0]
    first = lcsc.lookup(SYNTHETIC_C, fetch=fetch, now=lambda: t[0])
    t[0] += 60
    assert lcsc.lookup(SYNTHETIC_C, fetch=fetch, now=lambda: t[0]) == first
    assert len(fetch.urls) == 1
    t[0] += lcsc.CACHE_TTL_S
    lcsc.lookup(SYNTHETIC_C, fetch=fetch, now=lambda: t[0])
    assert len(fetch.urls) == 2


def _line(ref: str, c: str) -> BomLine:
    return BomLine(
        ref=ref,
        role="test",
        qty=2,
        prototype=PrototypePart(breakout_name="synthetic breakout"),
        pcb=PcbPart(chip="SYNTHETIC", lcsc=c),
        source="LIBRARY",
    )


def test_enrich_bom_fills_only_successful_lines(creds):
    bom = [_line("U1", SYNTHETIC_C), _line("U2", "C_TODO")]
    out = lcsc.enrich_bom(bom, fetch=ok_fetch())
    assert out[0].pcb.unit_price_usd == 0.75
    assert out[0].pcb.stock == 4321
    assert out[0].source == "LIVE"
    assert out[1] == bom[1]
    assert bom[0].pcb.unit_price_usd is None  # input not mutated
    assert lcsc.priced_count(out) == 1


def test_enrich_bom_without_credentials_is_unchanged():
    bom = [_line("U1", SYNTHETIC_C)]
    fetch = never_fetch()
    assert lcsc.enrich_bom(bom, fetch=fetch) == bom
    assert fetch.urls == []


def test_quote_credit_only_when_priced(creds):
    bom = lcsc.enrich_bom([_line("U1", SYNTHETIC_C), _line("U2", "C_TODO")], fetch=ok_fetch())
    quote = with_lcsc_credit(make_quote(bom), lcsc.priced_count(bom))
    assert quote.notes.endswith("Pricing and stock: LCSC.")
    assert quote.missing_prices == ["U2"]
    plain = make_quote([_line("U2", "C_TODO")])
    assert with_lcsc_credit(plain, 0) == plain


def test_lookup_sends_deterministic_signed_request(creds):
    fetch = ok_fetch()
    lcsc.lookup(SYNTHETIC_C, fetch=fetch, now=lambda: 1524662065.9, nonce=lambda: "n" * 16)
    assert len(fetch.urls) == 1
    q = urllib.parse.parse_qs(urllib.parse.urlparse(fetch.urls[0]).query)
    raw = f"key={SYNTHETIC_KEY}&nonce={'n' * 16}&secret={SYNTHETIC_SECRET}&timestamp=1524662065"
    assert q == {
        "key": [SYNTHETIC_KEY],
        "nonce": ["n" * 16],
        "timestamp": ["1524662065"],  # whole Unix seconds
        "signature": [hashlib.sha1(raw.encode()).hexdigest()],
        "currency": ["USD"],
    }
    assert SYNTHETIC_SECRET not in fetch.urls[0]


def test_lookup_passes_timeout(creds):
    seen = []

    def fetch(url, timeout):
        seen.append(timeout)
        return json.dumps(SYNTHETIC_RESPONSE).encode()

    lcsc.lookup(SYNTHETIC_C, fetch=fetch)
    assert seen == [lcsc.TIMEOUT_S] and 0 < lcsc.TIMEOUT_S <= 30


def test_unexpected_fetch_exception_returns_none_and_is_not_cached(creds):
    assert lcsc.lookup(SYNTHETIC_C, fetch=Recorder(exc=RuntimeError("boom"))) is None
    fetch = ok_fetch()
    assert lcsc.lookup(SYNTHETIC_C, fetch=fetch) is not None
    assert len(fetch.urls) == 1


@pytest.mark.parametrize("body", [None, 42, b"\xff\xfe", b""])
def test_non_json_or_non_bytes_body_returns_none(creds, body):
    assert lcsc.lookup(SYNTHETIC_C, fetch=Recorder(body=body)) is None


@pytest.mark.parametrize(
    "tiers",
    [
        [{"min_qty": 1, "price": "0.75"}],
        [{"min_qty": 1, "price": True}],
        [{"min_qty": 1, "price": -1}],
        [{"min_qty": "1", "price": 0.75}],
        [{"price": 0.75}],
        "not a list",
    ],
)
def test_bad_price_tiers_give_no_price(creds, tiers):
    payload = json.loads(json.dumps(SYNTHETIC_RESPONSE))
    payload["result"]["prices"] = tiers
    got = lcsc.lookup(SYNTHETIC_C, fetch=ok_fetch(payload))
    assert got == lcsc.PartPrice(unit_price_usd=None, stock=4321)


def test_infinite_price_is_rejected(creds):
    body = (
        b'{"success": true, "result": {"number": "C1234567", "quantity": 1,'
        b' "prices": [{"min_qty": 1, "price": Infinity}]}}'
    )
    assert lcsc.lookup(SYNTHETIC_C, fetch=Recorder(body=body)).unit_price_usd is None


def test_qty1_tier_is_picked_even_when_cheaper_tiers_come_first(creds):
    payload = json.loads(json.dumps(SYNTHETIC_RESPONSE))
    payload["result"]["prices"] = [
        {"min_qty": 1000, "price": 0.1},
        {"min_qty": 100, "price": 0.2},
        {"min_qty": 1, "price": 0.9},
    ]
    assert lcsc.lookup(SYNTHETIC_C, fetch=ok_fetch(payload)).unit_price_usd == 0.9


def test_bad_body_is_cached_for_ttl(creds):
    fetch = Recorder(body=b"not json")
    assert lcsc.lookup(SYNTHETIC_C, fetch=fetch, now=lambda: 1000.0) is None
    assert lcsc.lookup(SYNTHETIC_C, fetch=fetch, now=lambda: 1001.0) is None
    assert len(fetch.urls) == 1


def test_cache_is_per_c_number(creds):
    fetch = ok_fetch()
    lcsc.lookup(SYNTHETIC_C, fetch=fetch, now=lambda: 1000.0)
    lcsc.lookup("C7654321", fetch=fetch, now=lambda: 1000.0)  # SYNTHETIC
    assert len(fetch.urls) == 2


def test_stock_only_answer_does_not_mark_line_live(creds):
    payload = json.loads(json.dumps(SYNTHETIC_RESPONSE))
    payload["result"]["prices"] = []
    bom = [_line("U1", SYNTHETIC_C)]
    out = lcsc.enrich_bom(bom, fetch=ok_fetch(payload))
    assert out == bom
    assert lcsc.priced_count(out) == 0


def test_urllib_fetch_errors_hide_the_signed_url(monkeypatch):
    secret_url = "https://ips.lcsc.com/x?key=k&signature=SYNTHETIC-SIGNATURE"

    def http_error(url, timeout):
        raise urllib.error.HTTPError(url, 403, "Forbidden", {}, None)

    def timeout_error(url, timeout):
        raise TimeoutError("timed out")

    for fake, expected in [(http_error, "HTTP 403"), (timeout_error, "TimeoutError")]:
        monkeypatch.setattr(lcsc.urllib.request, "urlopen", fake)
        with pytest.raises(lcsc.FetchError) as info:
            lcsc.urllib_fetch(secret_url, 1.0)
        assert str(info.value) == expected
        assert info.value.__cause__ is None and info.value.__suppress_context__
        assert "SIGNATURE" not in repr(info.value)
