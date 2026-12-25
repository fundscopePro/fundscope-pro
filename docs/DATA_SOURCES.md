# Data source register

| Provider | Intended datasets | Role | Integration status | Access condition |
|---|---|---|---|---|
| AMFI MF feed | Mutual Fund NAV | Primary published NAV source | Parser, client, archive and controlled ingestion workflow implemented; no production ingestion | Confirm official endpoint/terms before first run |
| AMFI SIF feed | SIF NAV | Primary published NAV source | Parser, client and separate workflow path implemented; no production ingestion | Confirm official endpoint/terms before first run |
| SEBI | Regulations and circulars | Regulator | Reference only | Public regulatory material; retain document provenance |
| AMC official sources | Factsheets, holdings, AUM, TER, scheme documents | Primary disclosures | Not integrated | Verify terms and publication format per AMC |
| NSE / BSE | Benchmarks and market data | Exchange sources | Not integrated | Confirm data licence |
| Morningstar | Fund classifications and analytics | Commercial | Not connected | Contract/API entitlement required |
| Moneycontrol | Research/reference | Secondary/commercial | Not connected | Written permission/licence required |
| SIF360 | SIF reference/comparison | Secondary | Not connected | Verify methodology, lineage and terms before any use |
| AdvisorKhoj | Fund/advisor reference | Secondary | Not connected | Verify methodology, lineage and terms before any use |

## Integration gate
Before enabling an adapter, record owner, official documentation/endpoint, authentication, licence/terms, allowed use, refresh policy, schema, failure policy and permitted test fixtures. A public website does not imply an authorised data feed.

## Current AMFI usage status
The source register exposes AMFI MF and SIF feed endpoints as primary-source references, but `usage_terms_status=review_required` remains in force. Technical access, a successful archive, or a public endpoint does not establish rights to redistribute, republish or commercially use the data. Resolve the applicable AMFI terms and obtain any required permissions before public financial-data publication or commercial use.

