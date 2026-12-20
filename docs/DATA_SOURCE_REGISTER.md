# Fundscope Pro data-source register

This register distinguishes configured integrations from sources that require discovery, contracts, or permission. A source appearing here does not mean it is already connected.

| Source | Intended data | Authority | Current integration status | Required next action |
|---|---|---|---|---|
| AMFI Mutual Fund NAV download | Daily mutual-fund NAV snapshot | Primary industry association publication | Parser and ingestion endpoint implemented; live fetch not yet run in this environment | Run ingestion in deployed backend and validate counts/date |
| AMFI SIF NAV download | SIF NAV, scheme, plan, option, ISIN, NAV date | Primary industry association publication | Official text endpoint verified; parser, schema fields and ingestion not yet implemented | Implement eight-column SIF adapter and persist plan/option/strategy lineage |
| AMC websites/disclosures | Factsheets, portfolio, AUM, TER, scheme documents | Primary issuer disclosures | Not integrated | Build per-AMC adapters and document source-specific formats |
| SEBI | Regulations, circulars, regulatory notices | Regulator | Reference source only | Add document metadata/indexing pipeline |
| Morningstar | Research, performance, holdings and risk data | Commercial data provider | Not connected | Obtain licence, API credentials, permitted fields and redistribution rights |
| Moneycontrol | Market information and news | Secondary publisher | Not connected | Obtain written permission/licensed feed; no scraping without authorisation |
| SIF360 / AdvisorKhoj | Secondary comparison and research | Secondary sources | Not connected | Verify methodology, source lineage and terms before integration |

## AMFI Mutual Fund NAV

Official page: https://www.amfiindia.com/net-asset-value/nav-download
Current published text download endpoint configured in the application: https://portal.amfiindia.com/spages/NAVAll.txt

The parser retains scheme code, ISIN fields, scheme name, NAV, NAV date, AMC context, section context and original line. It skips malformed and non-positive NAV records. The API stores the source URL, retrieval timestamp, and primary-source status. This status means retrieved from the primary AMFI publication; it does not imply independent cross-source confirmation.

The ingestion endpoint is manually triggered for now. Production scheduling, retry policy, monitoring, and reconciliation must be deployed and tested before calling it automated/live.

## AMFI SIF NAV\n\nOfficial portal: https://www.amfiindia.com/sif/latest-nav/nav-download\nVerified official text endpoint: https://portal.amfiindia.com/spages/SIF_NAVAll.txt\n\nThe official text file uses eight semicolon-separated columns: scheme code, payout/growth ISIN, reinvestment ISIN, scheme name, plan, option, NAV, and date. It groups records beneath scheme-strategy headings and SIF/AMC headings. The endpoint was directly inspected; integration is not yet complete. Do not use the six-column mutual-fund parser for this feed.\n\n## No synthetic financial data

No seeded fund, NAV, AUM, performance, portfolio or benchmark values are included in the backend. Empty database responses are expected until ingestion is run successfully.
