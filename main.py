import argparse
import json
import math
import os
from pathlib import Path

import yaml
from scraper import SEC, filings
from extractor import extract
from exporter import export

ROOT = Path(__file__).resolve().parent


def screen(rows, keywords, minimum):
    for metadata, text in rows:
        folded = text.casefold()
        if keywords and not any(word.casefold() in folded for word in keywords):
            continue
        terms = extract(text)
        if (terms["deal_usd"] or 0) >= minimum:
            yield metadata | terms


def main():
    p = argparse.ArgumentParser(description="Screen EDGAR M&A filing candidates")
    p.add_argument("--config", type=Path, default=ROOT / "config.yaml")
    p.add_argument("--sector")
    p.add_argument("--days_back", type=int)
    p.add_argument("--min_deal_size", type=float)
    p.add_argument("--keywords", nargs="*")
    p.add_argument("--demo", action="store_true")
    p.add_argument("--output", type=Path)
    args = p.parse_args()
    cfg = yaml.safe_load((ROOT / "config.yaml").read_text())
    cfg.update(yaml.safe_load(args.config.read_text()) or {})
    cfg.update({k: v for k, v in vars(args).items() if v is not None})
    sectors = {k.casefold(): v for k, v in cfg["sectors"].items()}
    sector = cfg["sector"].casefold()
    if sector != "all" and sector not in sectors:
        p.error("Choose All or a sector defined in config.yaml")
    if not isinstance(cfg["days_back"], int) or cfg["days_back"] < 1:
        p.error("days_back must be a positive integer")
    minimum = float(cfg["min_deal_size"])
    if not math.isfinite(minimum) or minimum < 0:
        p.error("Minimum must be a nonnegative dollar amount")
    if not isinstance(cfg["keywords"], list):
        p.error("Use a YAML list for keywords")
    prefixes = tuple(map(str, sectors.get(sector, [])))
    if args.demo:
        samples = json.loads((ROOT / "samples.json").read_text())
        rows = ((r, r.pop("text")) for r in samples if not prefixes or r["sic"].startswith(prefixes))
    else:
        try:
            client = SEC(os.getenv("SEC_USER_AGENT", cfg.get("user_agent")))
        except ValueError as exc:
            p.error(str(exc))
        rows = filings(client, cfg["days_back"], prefixes)
    folder = args.output or Path("demo" if args.demo else "output")
    count = export(list(screen(rows, cfg["keywords"], minimum)), folder)
    print(f"{count} candidate filings saved in {folder.resolve()}")


if __name__ == "__main__":
    main()
