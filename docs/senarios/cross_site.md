## Scenario 2: Cross-Site Workflow Orchestration

**Researcher prompt:** "Run the GA4GH standard GATK germline variant calling pipeline on the WGS samples registered in site B's data catalog, using the compute available at site A."

**Agent workflow:**

- **Discovery:** Use the registry MCP to enumerate WES endpoints at site A and DRS/Data Connect endpoints at site B.
- **Tool resolution:** Resolve the GATK pipeline from Dockstore using TRS, obtaining a versioned, checksummed WDL descriptor.
- **Authorization:** Obtain cross-site Passport visas enabling the compute job at site A to pull input data from site B's DRS server.
- **Execution:** Submit the WDL workflow to site A's WES endpoint, with DRS URIs pointing to site B's data. Monitor and retrieve results.

![Cross-site Workflow Mermaid](cross-site.png)

# GA4GH Standards Gaps: Cross-Site GATK Scenario (G1–G15)


| ID | Step(s) | Component | Gap / Needed Standard or Extension |
|----|---------|-----------|------------------------------------|
| G1 | 2–5 | Registry | Site-scoped lookup: a standard way to query the Service Registry by organization or site ("Site A WES", "Site B DRS") and to link services to the same operating organization |
| G2 | 6–7 | Data Connect | Standard catalog schema for WGS samples (assay type, reference genome build, file format, coverage), so "WGS samples" is machine-queryable. Data Connect has no agreed biomedical data model for this. |
| G3 | 6–7 | Data Connect → DRS | Standard linkage from a sample record to its DRS URIs, including multi-file bundles (CRAM + CRAI, per-sample sets) |
| G4 | 8–9 | Registry (TRS) | Flag which TRS registries are trusted or approved, and which expose WES-runnable descriptors (here, Dockstore) |
| G5 | 10–11 | TRS | Descriptor pinning: a standard for immutable version identifiers and checksums, plus a way to express resource requirements (CPU, memory, disk) and container image digests for reproducibility |
| G6 | 12 | Agent / TRS / WES | Machine-readable compatibility check: WES-supported WDL versions and engine features (such as a `workflow_engine_versions` query), and a way to match workflow inputs to DRS data types and genome builds |
| G7 | 13–14 | Agent ↔ Researcher | Auditable approval record binding the researcher's confirmation to the exact descriptor version, datasets, and compute site |
| G8 | 15–16 | Passport Broker | Cross-site visas: a visa that authorizes a *third-party compute service* (Site A) to pull from Site B's DRS, not just the user. This needs delegation and audience-restricted tokens. |
| G9 | 15–16 | Passport Broker | Agent delegation (on-behalf-of): how an agent proves it acts for the researcher, with purpose-scoped, machine-evaluable data-use terms (DUO / ADA-M) |
| G10 | 17–18 | Passport Broker | Compute-scoped visas: attestation of Site A's environment (TRE accreditation) and the allowed workflow set. This needs a standard for how Site B decides to trust Site A's compute. |
| G11 | 19–20 | DRS | A standard "access check without download" call (pre-flight authorization). DRS has no dry-run endpoint. Also needed: egress and residency constraints for cross-site transfer. |
| G12 | 21–22 | WES | Credential pass-through: how visas travel in a run submission and reach the engine, with typed DRS URIs as workflow inputs, and token refresh for long-running jobs |
| G13 | 23–24 | WES ↔ DRS (cross-site) | Cross-site data transfer governance: egress approval, transfer logging, and an audit record on both sides. Data streams from Site B to A with no standard for who authorized what at transfer time. |
| G14 | 25–26 | WES | Extended run states (e.g., PAUSED_FOR_APPROVAL, auth-expired) and event/webhook notification instead of polling |
| G15 | 27–28 | WES / DRS | Output registration in DRS (ownership, inherited visas from Site B inputs, airlock or disclosure review) and run provenance (e.g., Workflow Run RO-Crate) |

## Cross-cutting

- Agent identity and end-to-end audit trail across all hops
- Agent-consumable service descriptions (MCP/OpenAPI bindings for GA4GH APIs)