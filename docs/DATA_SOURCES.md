# Data source register

| Provider | Intended datasets | Role | Integration status | Access condition |
|---|---|---|---|---|
| AMFI | MF NAV, SIF NAV | Primary published NAV source | Not implemented in clean v1 | Verify endpoint and terms |
| SEBI | Regulations and circulars | Regulator | Reference only | Public regulatory material |
| AMC official sources | Factsheets, holdings, AUM, TER, scheme documents | Primary disclosures | Not implemented | Verify terms and publication format |
| NSE / BSE | Benchmarks and market data | Exchange sources | Not implemented | Confirm data licence |
| Morningstar | Fund classifications and analytics | Commercial | Not connected | Contract/API entitlement |
| Moneycontrol | Research/reference | Secondary/commercial | Not connected | Written permission/licence |
| SIF360 | SIF reference/comparison | Secondary | Not connected | Verify methodology, lineage and terms |
| AdvisorKhoj | Fund/advisor reference | Secondary | Not connected | Verify methodology, lineage and terms |

## Integration gate
Before enabling an adapter, record owner, official documentation/endpoint, authentication, licence/terms, allowed use, refresh policy, schema, failure policy and permitted test fixtures. A public website does not imply an authorised data feed.
