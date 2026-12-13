# SEC M&A Deal Tracker

Screen public merger filings and review the quoted dollar amounts alongside their sources. Each row represents one filing. Multiple filings can refer to the same transaction.

## Breakup fee dashboard

Which filings disclose a breakup fee, and how large is it relative to the stated deal value? Search by company or filter by filing type. The median updates with your selection.

After the offline setup below, run

    python fee_dashboard.py demo/ma_deals_output.sqlite

Open **fees.html** in a browser. All data stays in the file. The fictional examples give two usable ratios of 3%. The third filing has no fee disclosure, so it contributes no ratio. For a live snapshot, replace demo/ with output/ in the command. Verify each fee payer and valuation basis before comparing transactions.

The optional browser test requires Playwright and Chromium.

    python -m pip install playwright
    python -m playwright install chromium
    python -m unittest browser_tests.test_dashboard

## Try it offline

Use Python 3.11+ from the project folder. On macOS or Linux run

    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt
    python main.py --demo
    python -m unittest -v

On Windows use py -m venv .venv and .venv\Scripts\Activate.ps1 in PowerShell instead of the first two commands.

Open demo/ma_deals_output.xlsx or query demo/ma_deals_output.sqlite. All three demo filings are fictional. Demo mode ignores dates.

| Synthetic buyer | Target | Value | Consideration | Breakup fee |
|---|---|---:|---|---:|
| Apex Systems | Birch Software | $2.4B | Cash | $72M |
| Harbor Bio | Vale Labs | $810M | Stock | Unknown |
| Lake Energy | Ridge Oil | $325M | Cash + Stock | $9.75M |

## Live screen

Replace the example with your actual name or organization and monitored email. Keep personal contact details out of Git. In a Mac or Linux terminal run

    export SEC_USER_AGENT="Your Name you@example.com"
    python main.py --sector Tech --days_back 30 --min_deal_size 100000000 --keywords "merger agreement" "acquisition"

In PowerShell set $env:SEC_USER_AGENT="Your Name you@example.com" first.

CLI options override config.yaml. Use --config local.yaml for overrides. The environment variable takes precedence over a local user_agent entry.

- days_back counts calendar days including today in New York. A daily index can be missing before publication or on holidays. Start with a few days to limit network traffic.
- sector defaults to All. Tech, Healthcare and Energy use editable filer SIC prefixes. The filer may be a holding company or a bidder. Unknown SICs drop out of sector-specific screens.
- min_deal_size uses inclusive USD units. Zero includes unknown values. Positive thresholds exclude them.
- keywords matches any case-insensitive substring. Pass --keywords alone to disable this screen.
- Each run replaces the workbook and deals table under output/ or demo/. Set --output to a fresh directory to retain older snapshots.

Example SQLite query

    SELECT filed, acquirer, target, deal_usd, breakup_usd, source
    FROM deals WHERE deal_usd IS NOT NULL ORDER BY deal_usd DESC;

## How it works

1. scraper.py reads [SEC daily indexes](https://www.sec.gov/Archives/edgar/daily-index/) and caches [submissions metadata](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) per CIK. It selects original S-4 and SC TO-T filings plus 8-K Item 1.01. It reads primary document text with a complete submission fallback when metadata is absent. Exhibits and amendments are excluded. Requests are spaced at least 250 ms apart per process with retries for transient failures. Run one instance and follow [SEC fair access guidance](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data).
2. extractor.py uses defined party aliases and acquisition verbs to infer roles. It scales USD amounts near transaction and fee labels. It checks for cash and share phrases independently.
3. exporter.py writes a filtered Excel sheet and a SQLite snapshot keyed by accession. Review value_evidence and fee_evidence against the source before using a result.

## Limits

Item 1.01 includes unrelated contracts. Long filings can mention multiple transactions or competing offers. The first matching amount may describe a different transaction. Equity and enterprise values can both qualify. Dollar signs are assumed to indicate USD. Unrecognized fields stay blank. Review source terms manually, especially reverse fees and mixed consideration. Offline tests use synthetic text and simulated SEC responses. Live coverage and accuracy have not been validated.

## Related open-source projects

For alternative approaches to SEC data, see [EdgarTools](https://github.com/dgunning/edgartools) for structured filing analysis and [sec-edgar-downloader](https://github.com/jadchaar/sec-edgar-downloader) for document downloads. This project implements its own retrieval and extraction rules.
