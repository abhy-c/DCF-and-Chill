# Finance Research Agent — 3-Statement Model + DCF (MVP scaffold)

[Built by Abhyudai Chauhan](https://abhy-c.github.io/)

[Portfolio case study](https://abhy-c.github.io/projects/finance-research-agent)

This repository implements the first steps of the PRD and Execution Plan:
- Phase 0: Repo scaffold, CI, docs.
- Phase 1 (partial): A testable, deterministic Entity Resolver (name → ticker/exchange/CIK) using only Python stdlib.
- Phase 2 (partial): Offline SEC, Market, and FX URL builders and parsers with unit tests.

What’s here now
- Two source docs: `prd.md`, `execution_plan_tasks_subtasks.md` (authoritative requirements).
- Python entity resolver module with unit tests.
- Ingestion clients: SEC (company-facts/frames parsing), Market (Stooq URL; Alpha Vantage parser), FX (exchangerate.host URL/parse).
- Minimal docs and a CI workflow (Python tests).

Local quickstart (no installs)
- Run tests: `python -m unittest -v`
- Try the resolver CLI:
  - `python -m services.resolver.cli "Apple"`
  - `python -m services.resolver.cli "Gooogle"` (intentional misspelling → Alphabet)

Configuration
- Create a `.env` (optional) or set env vars in your shell:
  - `SEC_USER_AGENT` — e.g., `FinanceResearchAgent/0.1 (your-email@example.com)`
  - `ALPHAVANTAGE_API_KEY` — optional; tests do not require live calls.

Planned next (per execution plan)
- Phase 2–3 scaffolds for SEC ingestion + mapping (std‑lib first, then providers behind feature flags).
- Backend API (POST /runs) once core pipeline stubs are in place.
- UI scaffold (Next.js) after we get permission to run a package manager.

Contributing & workflow
- Keep core math/mapping/forecasting as pure functions with clear inputs/outputs.
- Every step must be testable. Add unit tests for new modules. CI must stay green.

## License

This release uses the [Common Public Attribution License 1.0](LICENSE). Exhibit B specifies the on-screen credit and portfolio link for covered graphical interfaces, including in larger works.

The [earlier release](https://github.com/abhy-c/DCF-and-Chill/tree/d25cc43620903cf5d197ad1765bd8d4270ada0d0) was published under the [MIT license](LICENSE-MIT). That file preserves the prior terms and copyright notices.

## Filing-backed annual valuation

Built by Abhyudai Chauhan. The annual valuation and provenance implementation
uses SEC Company Facts and Submissions. The valuation Costco snapshot serves
as a regression benchmark. It keeps the existing sample-data run available.

Set `SEC_USER_AGENT` to a project name and your contact email. The annual model
uses the latest available 10-K on the selected date and reports the latest 10-Q
separately. Prices are entered manually with their dates.

```sh
python -m services.valuation.filing_run COST --price 1053.56 --price-date 2026-11-06 --as-of 2026-11-06
python -m services.valuation.filing_run ADBE
```

Pass a JSON object with `--assumptions` to override annual inputs. The same
operation is exposed at `POST /runs/filing-valuation` with a JSON body containing
`ticker` and optional `price`, `price_date`, `as_of`, and `assumptions`. Each reverse
DCF output changes one assumption at a time. A null value denotes an unbracketed
solution or an invalid sensitivity cell. The supplied quote is a comparison
input. If a price date is entered, it becomes the filing cutoff unless an explicit
cutoff is also supplied.
