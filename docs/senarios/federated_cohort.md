## Scenario 1: Federated Cohort Query and Variant Analysis

**Researcher prompt:** "I want to find datasets that include African-ancestry participants with type 2 diabetes phenotypes and run a variant quality filtering pipeline on those samples."

**Agent workflow:**

- **Discovery:** Query the GA4GH registry MCP server to identify Beacon and/or Data Connect endpoints at participating sites. Submit phenotype queries to discover cohorts matching the researcher's criteria.
- **Authorization:** Retrieve GA4GH Passport visas scoped to the identified datasets. Pass visas to DRS servers to resolve dataset access URLs.
- **Workflow selection:** Query Dockstore (TRS) to identify a suitable variant QC workflow available as a WES-submittable descriptor.
- **Execution:** Submit the WES workflow run to a participating compute site, referencing input data via DRS URIs. Monitor run status.
- **Results:** Return outputs (DRS-registered result files) and a run summary to the researcher.

![Federated Cohort Mermaid](federated_cohort.png)

You're right, there are 15 gaps in the diagram. I had folded two of them into other rows to hit 14. Here is the full list, with output registration split back out as G14 and extended run states as its own row.

# GA4GH Standards Gaps (G1–G15)

| ID | Step(s) | Component | Gap / Needed Standard or Extension |
|----|---------|-----------|------------------------------------|
| G1 | 2–3 | Registry | Service Registry / service-info capability metadata: supported query types, jurisdiction, data-use constraints |
| G2 | 4–5 | Beacon / Data Connect | Shared vocabularies for ancestry (genetic vs. self-reported) and T2D (e.g., HPO/MONDO, Phenopackets, OMOP); cohort-level Beacon filtering terms |
| G3 | 4–5 | Beacon / Data Connect → DRS | Standard linkage from a matched dataset/cohort to the DRS URIs that resolve it |
| G4 | 6–7 | Passport Broker | Agent delegation (on-behalf-of / token exchange) and purpose-scoped, machine-evaluable visas (DUO / ADA-M) |
| G5 | 8–9 | DRS | Data location and residency constraints returned alongside access URLs (needed for placement decisions at step 19) |
| G6 | 10–11 | Registry (TRS) | Metadata flagging which TRS entries are WES-submittable and which engines they support (WDL, CWL, Nextflow) |
| G7 | 12–13 | TRS | Semantic search by function and input/output types (e.g., EDAM annotations) |
| G8 | 14 | Agent / TRS | Workflow trust and validation status (signed/approved, test results) plus machine-readable input-compatibility check against dataset types and formats |
| G9 | 15–16 | Agent ↔ Researcher | Auditable human-approval record linking the researcher's decision to the later run |
| G10 | 17–18 | Registry (WES) | Compute capability, location, and TRE accreditation metadata (region, cloud, cost) |
| G11 | 19 | Agent | Policy language for data-to-compute placement rules (residency, code-to-data, egress limits); candidates: DUO, ODRL |
| G12 | 20–21 | Passport Broker | Compute-scoped visas: environment attestation, allowed workflow set |
| G13 | 22 | WES | Credential pass-through to the workflow engine and typed DRS URI inputs; cross-service token propagation |
| G14 | 23–24 | WES | Extended run states (e.g., PAUSED_FOR_APPROVAL) and event/webhook notification instead of polling |
| G15 | 25–26 | WES / DRS | Output registration in DRS (ownership, inherited visas, airlock/disclosure review) and run provenance (e.g., Workflow Run RO-Crate) |

## Cross-cutting

- Agent identity and end-to-end audit trail across all hops
- Agent-consumable service descriptions (MCP/OpenAPI bindings for GA4GH APIs)
