"""Discover accessions in SEC daily indexes and enrich from the submissions API."""
import json
import logging
import re
import time
from datetime import datetime, timedelta
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from lxml import html

BASE = "https://www.sec.gov/Archives/"
FORMS = {"8-K", "S-4", "SC TO-T"}


class SEC:
    def __init__(self, agent):
        if not re.fullmatch(r"[ -~]+ [^\s@]+@[^\s@]+\.[^\s@]+", agent or ""):
            raise ValueError("Set SEC_USER_AGENT to your name or organization followed by a real contact email")
        self.agent = agent
        self.last = -1

    def get(self, url):
        for attempt in range(4):
            time.sleep(max(0, self.last + 0.25 - time.monotonic()))
            self.last = time.monotonic()
            try:
                with urlopen(Request(url, headers={"User-Agent": self.agent}), timeout=45) as r:
                    return r.read()
            except HTTPError as exc:
                if exc.code not in (429, 500, 502, 503, 504) or attempt == 3:
                    raise
                delay = exc.headers.get("Retry-After", "")
                time.sleep(max(2 ** attempt, int(delay) if delay.isdigit() else 10))
            except (URLError, TimeoutError):
                if attempt == 3:
                    raise
                time.sleep(2 ** attempt)


def index_rows(data):
    for line in data.decode("latin1").splitlines():
        parts = line.split("|")
        if len(parts) == 5 and parts[2] in FORMS and parts[0].isdigit():
            cik, name, form, filed, path = parts
            yield int(cik), name, form, filed, path


def clean(raw):
    doc = html.fromstring(raw, parser=html.HTMLParser(encoding="utf-8", huge_tree=True))
    for el in doc.xpath('//script|//style|//*[name()="ix:header"]'):
        el.drop_tree()
    return " ".join(" ".join(doc.itertext()).split())


def filings(sec, days, sector=None):
    today = datetime.now(ZoneInfo("America/New_York")).date()
    companies, seen = {}, set()
    indexes = 0
    for offset in range(days):
        day = today - timedelta(days=offset)
        if day.weekday() >= 5:
            continue
        url = BASE + f"edgar/daily-index/{day.year}/QTR{(day.month-1)//3+1}/master.{day:%Y%m%d}.idx"
        try:
            data = sec.get(url)
        except HTTPError as exc:
            if exc.code != 404:
                raise
            logging.warning("No published index for %s", day)
            continue
        indexes += 1
        for cik, name, form, filed, path in index_rows(data):
            acc = path.split("/")[-1].removesuffix(".txt")
            if acc in seen:
                continue
            if cik not in companies:
                obj = json.loads(sec.get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json"))
                recent = obj["filings"]["recent"]
                companies[cik] = (obj.get("sic") or "", dict(zip(
                    recent["accessionNumber"], zip(recent["items"], recent["primaryDocument"]))))
            sic, records = companies[cik]
            if sector and not any(sic.startswith(str(p)) for p in sector):
                continue
            items, primary = records.get(acc, ("", ""))
            if form == "8-K" and items and "1.01" not in re.split(r"[,\s]+", items):
                continue
            if primary:
                source = BASE + f"edgar/data/{cik}/{acc.replace('-', '')}/{quote(primary)}"
                raw = sec.get(source)
            else:
                source = BASE + path
                submission = sec.get(source)
                match = re.search(rb"<DOCUMENT>\s*<TYPE>" + re.escape(form.encode()) +
                                  rb"\s.*?<TEXT>(.*?)</TEXT>", submission, re.I | re.S)
                if not match:
                    logging.warning("No primary document for %s", acc)
                    continue
                raw = match[1]
            body = clean(raw)
            if form == "8-K" and not items and not re.search(r"\bitem\s*1\s*\.\s*01\b", body, re.I):
                continue
            seen.add(acc)
            yield dict(accession=acc, filed=filed, form=form, filer=name, sic=sic, source=source), body
    if not indexes:
        logging.warning("No daily indexes available for this window")
