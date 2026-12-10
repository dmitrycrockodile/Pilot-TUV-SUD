# Client demonstration guide

## Purpose and honest framing

Demonstrate a local prototype for station research, evidence review and comparison with nearby businesses. This is a workflow demonstration, **not a completed market study or proof of coverage, extraction accuracy, driving times, customer relationships or production readiness**. The real pilot and its acceptance thresholds still need to be agreed and measured.

The supplied data has different origins:

- Thirteen addresses and associated research notes were collected in a separate pilot on 21–22 November 2026. They are historical assertions, not necessarily 13 independent businesses, and need review for freshness, accuracy and sharing rights. An earlier manually sourced station fixture may duplicate the first address.
- Saved historical OSRM/FOSSGIS road-model routes cover three targets and nine TÜV SÜD sites per target; they are estimates without live traffic or verified entrances. They do not establish customer relationships or market completeness.
- Three station profiles and their nearby examples are fictional. The mock analysis returns a fixed fixture; mock routing uses straight-line distance at 30 km/h, not driving time.
- Imported data is supplied by the user, not independently verified. Search candidates, model proposals and exact quotes are not equivalent to verified facts. Employee and lane counts are manually entered, not automatically extracted.

Label these distinctions verbally and on any exported material. Do not present a screenshot, mock result or manually sourced fixture as a completed real pilot.

## Prepare the offline demonstration

1. Use an approved local machine and synthetic or otherwise authorized data. If needed, set `PILOT_DB` to a fresh, dedicated SQLite path before starting so existing review data is not exposed or changed. The database persists across restarts; protect it and do not commit or share it casually.
2. From the project directory run `python3 server.py`, then open `http://127.0.0.1:8765`. Stop with Ctrl+C. No installation, credentials, internet or paid calls are required for the offline path. The server is localhost-only and not a production server.
3. Prepare a small synthetic UTF-8 CSV for each import type if demonstrating imports: station headers `id,name,org,address,lat,lng`; business headers `id,name,category,address,lat,lng`. In the import mapping, enter the exact matching source header for each field, or choose a constant. Preview before committing. Use unique IDs and coordinates. The first worksheet of XLSX is also supported; formula cells are rejected. Imports are insert-only and atomic, with a 300 KB UI limit.
4. Ensure provider credentials are not loaded from either the environment or the local `.env`, and select mock modes. Do not press live provider controls during the offline demonstration. The station overview loads OpenStreetMap tiles unless network access is blocked.

## Suggested end-to-end walkthrough

1. **Inspect and qualify the shortlist.** Open Station research, distinguish the sourced fixture from the fictional profiles, and show the source and quote for a proposed service claim. Explain that source evidence and an exact quote do not establish semantic correctness or current validity.
2. **Review a claim.** Inspect a proposed PTI/SGA/GGA value, edit its review status and save it. Show that the decision persists on reopening. Explain that claim review does not record reviewer identity or a full edit history; station edits are recorded separately. A reviewer must decide whether evidence actually supports the claim.
3. **Show analysis as a mock.** Select the earlier manually sourced fixture (separate from the historical record) and press **Preview mock extraction** to inspect the fixed fixture. Explain that it is not a live extraction of the supplied page. The separate live analysis form sends source text to a configured provider; saving a proposal is explicit, and reviewed claims are protected from overwrite. For real pages, the interface supports up to five explicitly selected URLs, fetched and analyzed individually; do not fetch them in this offline walkthrough.
4. **Import and compare.** Import the prepared synthetic station and business files, select the imported station and businesses, and calculate a mock comparison. Show the 15-minute display filter and saved comparison. State clearly that the estimate is based on straight-line distance and assumed speed, not a road route or driving-time boundary. The location view is schematic, with no roads or driving-time contours.
5. **Review relationships and exports.** Create a company record and explicitly link a station with review evidence; links are not inferred or merged by name. Enter a company employee count and station lane count with supporting references, and set a Whitespot class only when supplied. Show the quality report, claim CSV and linked ZIP export, including the ID-linked tables, coverage by station kind and mock labels. Inspect an export before sharing and describe it as a demonstration output, not a verified research deliverable.

If an action cannot be completed or produces an unexpected result, say so and record it; do not substitute an invented success. Importing, editing and saving alter the selected local database.

## What a real pilot must establish

No real pilot results or performance figures are asserted here. Before running one, agree the station universe, geography, permitted sources, target fields and human-review protocol. Preserve a dated sample and a reproducible record of the run, including source URLs, access dates, quotes, model/provider and settings where applicable, reviewer decisions, exceptions and export versions. Check current source information and applicable terms.

Agree denominators, sampling method and acceptance thresholds with the client **before** evaluation. At minimum collect:

| Measure | Evidence and calculation to agree |
| --- | --- |
| Coverage | Eligible stations found and reviewed / independently agreed in-scope station universe; document exclusions and unknowns. Search is not exhaustive. |
| Field accuracy | Human-adjudicated correct values / evaluated proposed values, by field (including PTI/SGA/GGA); record false positives, false negatives, unknowns and conflicting evidence. |
| Evidence quality | Claims with an accessible, relevant source and supporting quote / claims evaluated; assess semantic support and freshness, not just exact quote matching. |
| Review effort | Time per station and per reviewed claim, sample size, reviewer and rework; compare with an agreed manual baseline. |
| Route and location quality | Verified coordinates and successful provider routes / attempted cases, and a comparison against an agreed reference and threshold. Distinguish straight-line mock estimates from actual provider routes. |
| Operational outcomes | Import/export reconciliation, failed requests and reasons, latency, provider usage and actual cost per run/station; retain failures, not only successes. |

Use independently checked reference data and a defined adjudication process, including handling of uncertain or missing values. Report sample size and limitations alongside results. Provider integrations have only been tested with mocked responses, not live credentials; OmniRouter compatibility is not yet live-tested.

## Privacy, external requests and costs

- Obtain authorization for source material, personal data and client data before importing, collecting or transmitting it. Minimize data, define retention and deletion, restrict local database and export access, and agree who can see evidence and provider outputs. Local storage is not a substitute for a production security or audit design.
- Live analysis sends supplied source text to the explicitly selected provider when **Analyze** is pressed and may incur charges. Review provider terms, data processing, retention, region and approved content first. Never put secrets in source text, screenshots, exports or shared configuration. Saving a proposal is a separate action.
- Explicit website fetches contact public HTTPS sites. Check site terms and robots rules before collection; the collector does not do so automatically. Selected page content may subsequently be sent to an AI provider for analysis.
- Google Places, Geocoding and Routes require configured access and can incur charges. Google route comparison makes a request per selected business after confirmation. Review Google storage and display terms, billing, quotas and access before use; a Google subscription does not necessarily include Maps Platform API access. Search results are unverified, may be incomplete and do not establish affiliation.
- Obtain explicit approval and a budget cap before any live calls. `python3 check_google.py` only checks whether a key is configured; `python3 check_google.py --live` sends exactly three potentially billable requests. Do not run the live check without approval. Keep keys in environment variables or the ignored local `.env`, never in a shared file or repository.

## Questions for the client

1. What geography, station universe, organizations and time period are in scope, and what authoritative reference defines coverage?
2. What do PTI, SGA and GGA mean operationally, and what evidence and confidence are required for each field? Are employee and lane counts required, and from which permitted sources?
3. Which businesses and relationships matter, and how should company affiliation and ambiguous or conflicting evidence be adjudicated?
4. Is proximity straight-line distance or actual driving time? Which origins, departure assumptions, travel modes and thresholds apply?
5. Which data and websites may be used, retained and sent to external providers? What privacy, residency, retention, access and deletion requirements apply?
6. Which providers, models, Google services, budget, quotas and live-test approvals are available? Who owns the credentials and costs?
7. What sample, baseline, thresholds and acceptance owner will determine pilot success? What export schema, review history and production controls are required?

## Acceptance checklist

**Demonstration**

- [ ] Offline run uses a dedicated dataset and mock modes; synthetic and sourced material are clearly distinguished.
- [ ] A source, proposed claim, human review and persisted result are shown without claiming verification beyond the evidence.
- [ ] Synthetic import, mock comparison, saved result and export are demonstrated or any failure is disclosed.
- [ ] Mock travel times, unverified candidates, manual counts, missing claim audit history and other relevant limitations are explained.
- [ ] No external calls or data sharing occur without prior approval.

**Real pilot readiness and acceptance — not yet established**

- [ ] Scope, authorized sources, representative sample, ground truth and adjudication process are agreed.
- [ ] Metrics, denominators, baselines, thresholds and named acceptance owner are agreed in advance.
- [ ] Privacy, provider terms, credentials, budget, retention and security requirements are approved; live integrations are tested with authorized data.
- [ ] Results, failures, evidence, reviewer decisions and actual costs are recorded and independently checked against the agreed thresholds.
- [ ] Client reviews the deliverables and explicitly accepts or records outstanding gaps; no production-readiness claim is made without a separate assessment.
