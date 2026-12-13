"""Context-sensitive extraction. Retain evidence for manual review."""
import re
from decimal import Decimal

NAME = r"[A-Z][\w&'’-]*(?:[ ,]+(?:[A-Z][\w&'’-]*|of|and|the)){0,9}\.?"
ALIAS = r'\s*\(\s*(?:the )?"?'
PAIR = re.compile(rf"(?P<a>{NAME}) (?:has agreed to|agreed to|will|plans to|proposes to|to) "
                  rf"(?:acquire|purchase|buy) (?:all (?:outstanding )?shares of )?(?P<t>{NAME})")
MONEY = r"(?:US\s*)?\$\s*(?P<number>\d[\d,]*(?:\.\d+)?)\s*(?P<unit>billion|million|thousand|bn|mm|[mbk])?\b"
VALUE = r"(?:enterprise value|equity value|deal value|transaction value|total consideration|aggregate (?:merger |cash )?consideration|aggregate purchase price|purchase price|transaction (?:is )?valued|valued at)"
FEE = r"(?:termination|break[- ]?up) fee"
SCALE = {None: 1, "billion": 10**9, "bn": 10**9, "b": 10**9,
         "million": 10**6, "mm": 10**6, "m": 10**6, "thousand": 1000, "k": 1000}


def amount(text, label):
    bridge = r'[\s,:]*(?:(?:is|of|at|equal to|approximately|about|in the amount of|will be|estimated|valued at|up to)\s+)*'
    for pattern in (label + bridge + MONEY, MONEY + r"\s+(?:in )?" + label):
        for m in re.finditer(pattern, text, re.I):
            if re.match(r"\s*(?:per|for each|/)\s*(?:common )?share", text[m.end():], re.I):
                continue
            if re.search(r"(?:reverse|parent|buyer)\s+$", text[:m.start()], re.I) and label == FEE:
                continue
            n = Decimal(m["number"].replace(",", ""))
            return float(n * SCALE[(m["unit"] or "").lower() or None]), m.group()
    return None, ""


def role(text, aliases):
    m = re.search(rf'({NAME}){ALIAS}(?:{aliases})"?\s*\)', text)
    return m[1] if m else None


def extract(text):
    text = " ".join(text.replace("“", '"').replace("”", '"').split())
    pair = PAIR.search(text)
    buyer = role(text, "Parent|Acquirer|Purchaser|Buyer") or (pair["a"] if pair else None)
    target = role(text, "Target|Company|Issuer") or (pair["t"] if pair else None)
    value, ve = amount(text, VALUE)
    if value is None and pair:
        value, ve = amount(text[pair.end():pair.end()+120], r"^\s*for")
    fee, fe = amount(text, FEE)
    cash = re.search(r"\ball[- ]cash\b|\$\s*[\d,.]+(?: per share)? in cash|cash consideration|cash and (?:common )?stock", text, re.I)
    stock = re.search(r"\ball[- ]stock\b|stock[- ]for[- ]stock|stock consideration|cash and (?:common )?stock|[\d.]+ shares? of [\w .]{0,55}common stock", text, re.I)
    kind = "Cash + Stock" if cash and stock else "Cash" if cash else "Stock" if stock else None
    return dict(acquirer=buyer, target=target, deal_usd=value, consideration=kind,
                breakup_usd=fee, value_evidence=ve, fee_evidence=fe)
