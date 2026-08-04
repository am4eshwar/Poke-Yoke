# Access Model — IAM Conditions & RLS Rationale

This document maps each principal to its role, condition, and the reasoning behind the access grant. It serves as the security reference for auditors and reviewers.

---

## IAM Condition Bindings

### 1. Data Engineers Group → D0 Raw Landing Bucket

| Attribute | Value |
|---|---|
| **Principal** | `group:data-engineers@example.com` |
| **Resource** | D0 Raw Landing GCS Bucket |
| **Role** | `roles/storage.objectViewer` |
| **Condition Type** | Resource-name prefix (CEL) |
| **CEL Expression** | `resource.name.startsWith("projects/_/buckets/{bucket}/objects/raw/")` |

**Rationale**: Data engineers need to read raw ingested files for ETL pipeline development and debugging. However, they should NOT access staging, processed, or archive prefixes in the same bucket. The CEL prefix condition ensures they can only view objects under the `raw/` path — any attempt to read `staging/` or other prefixes is silently denied by GCP IAM.

---

### 2. Analytics Service Account → D1 Staged/Enforced Dataset

| Attribute | Value |
|---|---|
| **Principal** | `serviceAccount:analytics-pipeline@poka-yoke-504410.iam.gserviceaccount.com` |
| **Resource** | D1 Staged/Enforced BigQuery Dataset |
| **Role** | `roles/bigquery.dataViewer` |
| **Condition Type** | Time-bound expiry (CEL) |
| **CEL Expression** | `request.time < timestamp("2027-01-01T00:00:00Z")` |

**Rationale**: The analytics pipeline service account requires read access to the staged dataset for downstream reporting and dashboards. The time-bound condition ensures this access automatically expires on the specified date without requiring manual revocation. This is critical for staging environments where access should be temporary — if the service account is compromised after the expiry date, GCP denies all requests without any human intervention.

---

### 3. Dataset-Level Access Blocks (Non-Conditional)

| Principal | Role | Rationale |
|---|---|---|
| `projectOwners` | `OWNER` | Administrative access for dataset management. Cannot be removed without breaking BigQuery operations. |
| `data-engineers@` group | `WRITER` | ETL pipeline loads validated data from D0 into D1 tables. WRITER allows `INSERT`, `UPDATE`, `LOAD` operations. |
| `analytics-pipeline@` SA | `READER` | Downstream queries for reporting. Scoped further by time-bound IAM condition above. |

> **Note**: BigQuery's default `projectEditors` and `projectViewers` bindings are **intentionally stripped**. Only the principals listed above have dataset access. This prevents the common misconfiguration where any project editor can read sensitive student data.

---

## Row-Level Security (RLS) Policies

### Policy: `apac_region_filter`

| Attribute | Value |
|---|---|
| **Table** | `student_onboarding` |
| **Grantees** | `group:analyst-apac@example.com` |
| **Filter Predicate** | `region = 'APAC'` |

**Effect**: Any query from APAC analysts against `student_onboarding` automatically has `WHERE region = 'APAC'` injected by BigQuery. They cannot see EMEA or AMER rows — the filter is enforced at the storage layer, not the application layer.

### Policy: `data_engineer_full_access`

| Attribute | Value |
|---|---|
| **Table** | `student_onboarding` |
| **Grantees** | `group:data-engineers@example.com` |
| **Filter Predicate** | `TRUE` |

**Effect**: Data engineers see all rows across all regions. The `TRUE` predicate means no filtering is applied. This is necessary for ETL operations that must process the full dataset.

---

## Security Layer Summary

```
Layer 1: CMEK Encryption     → Data at rest encrypted with customer-managed key (revocable)
Layer 2: Uniform Bucket ACL  → No per-object ACLs, no accidental public objects
Layer 3: Public Access Block  → Enforced at org-policy level, overrides any bucket ACL
Layer 4: Conditional IAM      → CEL expressions add prefix/time constraints beyond flat roles
Layer 5: Row-Level Security   → Same table, different rows per principal at query time
```

Each layer operates independently — compromising one does not bypass the others.
