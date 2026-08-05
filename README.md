# Poka-Yoke: Staging System Integrity Restoration

IaC, CI/CD, and schema validation project that restores system integrity after unencrypted API credentials were pushed to code and a schema mismatch broke downstream analytics.

---

## Architecture Diagram

```mermaid
flowchart TB
    subgraph CICD["Task 2: CI/CD Fail-Closed Gate"]
        direction TB
        PUSH["Git Push / PR"] --> G1["Gate 1: terraform fmt"]
        G1 --> G2["Gate 2: terraform validate"]
        G2 --> G3["Gate 3: tflint"]
        G3 --> G4["Gate 4: tfsec"]
        G4 --> G5["Gate 5: gitleaks"]
        G5 --> G6["Gate 6: ruff + bandit"]
        G6 -->|ALL PASS| DEPLOY["Deploy Job"]
        G6 -->|ANY FAIL| QUARANTINE["Quarantine Job"]
        QUARANTINE --> LABEL["Label PR: quarantined"]
        QUARANTINE --> P0["Create P0 Issue"]
    end

    subgraph INFRA["Task 1: Terraform IaC"]
        direction TB
        DEPLOY --> TF_APPLY["terraform apply"]
        TF_APPLY --> KMS["KMS Key Ring + Crypto Key"]
        KMS --> D0["D0: GCS Raw Landing Bucket"]
        KMS --> D1["D1: BigQuery Staged Dataset"]
        D1 --> TABLE["student_onboarding Table"]
        TABLE --> RLS_APAC["RLS: APAC Region Filter"]
        TABLE --> RLS_FULL["RLS: Engineer Full Access"]
        D0 --> IAM_PREFIX["IAM: CEL Prefix Condition"]
        D1 --> IAM_TIME["IAM: CEL Time-Bound Condition"]
    end

    subgraph APP["Task 3: Django + DCYN Validation"]
        direction TB
        JSON["JSON Payload"] --> SER["DRF Serializer"]
        SER -->|"Layer 1: Field Validators"| FIELD["RegexValidator / ChoiceField / MinMax"]
        FIELD --> DCYN["DCYN Engine"]
        DCYN -->|"Layer 2: Binary YES/NO Chain"| CHK1["PRESENT"]
        CHK1 --> CHK2["TYPE"]
        CHK2 --> CHK3["FORMAT"]
        CHK3 --> CHK4["RANGE"]
        CHK4 --> CHK5["ALLOWED"]
        CHK5 --> CHK6["CUSTOM"]
        CHK6 -->|ALL YES| DB["SQLite / BigQuery D1"]
        CHK6 -->|ANY NO| REJECT["400 Bad Request"]
    end

    D0 -.->|"ETL Pipeline"| D1
    TABLE -.->|"Schema Contract"| SER

    style CICD fill:#1a1a2e,stroke:#e94560,color:#eee
    style INFRA fill:#16213e,stroke:#0f3460,color:#eee
    style APP fill:#0f3460,stroke:#533483,color:#eee
    style QUARANTINE fill:#b60205,stroke:#b60205,color:#fff
    style DEPLOY fill:#238636,stroke:#238636,color:#fff
    style REJECT fill:#b60205,stroke:#b60205,color:#fff
    style DB fill:#238636,stroke:#238636,color:#fff
```

---

## Project Structure

```
Poke-Yoke/
|-- terraform/
|   |-- bootstrap/main.tf          # One-time state bucket + API enablement
|   |-- main.tf                    # ENTRY POINT (Task 1): D0, D1, IAM, RLS
|   |-- variables.tf               # 10 validated input variables
|   |-- outputs.tf                 # Resource IDs + verification CLI commands
|   |-- versions.tf                # Provider pinning (google ~> 7.0)
|   +-- backend.tf                 # GCS remote state
|-- .github/workflows/
|   +-- poka-yoke-gate.yml         # ENTRY POINT (Task 2): 6-gate pipeline
|-- django_app/onboarding/
|   |-- dcyn.py                    # ENTRY POINT (Task 3): DCYN validation engine
|   |-- serializers.py             # ENTRY POINT (Task 3): DRF serializer + DCYN
|   |-- models.py                  # ORM model mirroring BigQuery schema
|   |-- views.py                   # REST API (CRUD + validation + schema)
|   |-- urls.py                    # /api/onboard/ routes
|   +-- tests.py                   # 35+ unit and integration tests
|-- .gitleaks.toml                 # 11 secret detection regex rules
|-- .tflint.hcl                    # 9 Terraform lint rules + Google plugin
+-- pyproject.toml                 # Ruff (14 rule categories) + Bandit config
```

---

## Task 1: Terraform Secure Staging Provisioning

**Entry Point:** [terraform/main.tf](terraform/main.tf) -- Terraform reads this as the resource graph and provisions resources in dependency order via `terraform apply`.

`main.tf` is organized into six sections that execute as one atomic plan:

| Section | Resources | What It Does |
|---|---|---|
| 1. KMS | Key ring + crypto key | CMEK encryption with 90-day auto-rotation. `prevent_destroy = true` guards against key deletion. GCS and BigQuery service agents get encrypter/decrypter IAM grants |
| 2. D0 Bucket | `google_storage_bucket` | Raw landing with uniform ACL, public access prevention, versioning, CMEK encryption, and lifecycle rules (Nearline at 90d, delete at 365d) |
| 3. D1 Dataset | `google_bigquery_dataset` | Schema-enforced staging with `delete_contents_on_destroy = false`, CMEK at dataset level, IAM managed via external bindings |
| 4. Table Schema | `google_bigquery_table` | 13-column `student_onboarding` schema defined with `jsonencode()`. This is the authoritative contract -- Django model and DCYN specs must match |
| 5. IAM (CEL) | Two conditional bindings | Resource-name prefix restricts D0 reads to `raw/` path. Time-bound condition auto-expires D1 analytics access |
| 6. RLS | Two row access policies | APAC analysts see only `region = 'APAC'` rows. Data engineers get `TRUE` (unfiltered). Enforced at BigQuery storage layer |

**Supporting files:** [variables.tf](terraform/variables.tf) (regex-validated inputs), [versions.tf](terraform/versions.tf) (provider pinning), [backend.tf](terraform/backend.tf) (GCS remote state), [outputs.tf](terraform/outputs.tf) (resource IDs + verification commands), [bootstrap/main.tf](terraform/bootstrap/main.tf) (state bucket + API enablement), [docs/access_model.md](docs/access_model.md) (IAM/RLS rationale)

**Tools:** Terraform >= 1.5.0, Google Cloud Provider ~> 7.0 (GA + Beta), GCP KMS, GCS, BigQuery

---

## Task 2: Poka-Yoke CI/CD Build Gate

**Entry Point:** [.github/workflows/poka-yoke-gate.yml](.github/workflows/poka-yoke-gate.yml) -- GitHub Actions executes this on every push/PR. Implements fail-closed design: build is blocked unless all gates pass.

### Three Jobs

**Job 1: `gate` -- Six sequential checks, each `exit 1` on failure:**

| Gate | Tool | What It Catches |
|---|---|---|
| 1/6 | `terraform fmt -check` | Formatting deviations from canonical HCL style |
| 2/6 | `terraform validate` | Syntax errors, invalid arguments, type mismatches (runs with `-backend=false`, no GCP creds needed) |
| 3/6 | `tflint` v0.50.3 | Naming violations, undocumented variables, deprecated syntax (9 rules via [.tflint.hcl](.tflint.hcl)) |
| 4/6 | `tfsec` v1.0.3 | IaC security misconfigurations (MEDIUM+ severity, `soft_fail: false`) |
| 5/6 | `gitleaks` v8.18.2 | Hardcoded secrets across full git history (11 rules via [.gitleaks.toml](.gitleaks.toml): GCP keys, API keys, passwords, PEM keys, DB connection strings, Django SECRET_KEY, JWTs, AWS keys) |
| 6/6 | `ruff` + `bandit` | Python lint (14 rule categories via [pyproject.toml](pyproject.toml)) + security scan (SQL injection, hardcoded creds, insecure functions) |

**Job 2: `quarantine`** -- Runs on `if: failure()`. Labels PR as `quarantined` + `security-review-required`, posts remediation comment. On main branch pushes, creates a P0 security issue with commit SHA and revert instructions.

**Job 3: `deploy`** -- Runs on `if: success() && ref == main`. Authenticates via GitHub Secrets (never in code), runs `terraform plan` then `terraform apply`.

**Engineering rationale:** Gates are ordered fast-to-slow so developers get immediate feedback. `concurrency: cancel-in-progress: true` kills stale runs on rapid pushes. No `continue-on-error` anywhere -- a broken scanner means build denial, not silent passthrough.

---

## Task 3: Schema Mapping and DCYN Validation

**Entry Points:**
- [django_app/onboarding/dcyn.py](django_app/onboarding/dcyn.py) -- Standalone DCYN validation engine
- [django_app/onboarding/serializers.py](django_app/onboarding/serializers.py) -- DRF serializer integrating DCYN

### DCYN Engine (dcyn.py)

Deconstructs JSON payloads into binary YES/NO checks, eliminating human judgment. Each field runs through a six-stage check chain that short-circuits on first failure:

**PRESENT** (is value provided?) --> **TYPE** (correct Python type? guards against bool-as-int) --> **FORMAT** (matches regex?) --> **RANGE** (length/value in bounds?) --> **ALLOWED** (in enumerated choices?) --> **CUSTOM** (predicate function, e.g. consent must be True)

The `STUDENT_ONBOARDING_SPECS` tuple declares all 12 validated fields with constraints mirroring the BigQuery schema in `main.tf`. `DCYNCheck` and `DCYNResult` are frozen dataclasses (immutable after creation). `student_onboarding_validator` is a pre-configured singleton imported by both `serializers.py` and `views.py`.

### DRF Serializer (serializers.py)

Dual-layer validation -- DRF constraints catch violations first, then DCYN provides an independent second pass:

- **Layer 1 (DRF):** Explicit field declarations with `RegexValidator`, `ChoiceField`, `MinValueValidator`, `MaxValueValidator`, `UniqueValidator`. Eight `validate_<field>()` methods normalize data (lowercase email, trim whitespace, round GPA).
- **Layer 2 (DCYN):** The `validate()` method calls `student_onboarding_validator.get_errors()`. Any DCYN "NO" raises `ValidationError`.
- **Cross-field:** GRADUATED status requires GPA.

**Supporting files:** [models.py](django_app/onboarding/models.py) (ORM model matching BigQuery schema), [views.py](django_app/onboarding/views.py) (CRUD + `/validate/` dry-run + `/schema/` introspection), [tests.py](django_app/onboarding/tests.py) (35+ tests)

**Tools:** Django >= 4.2, DRF >= 3.15, Python dataclasses (frozen), Python re (regex), SQLite

---

## Engineering Logic

### Fail-Closed Linter Gates

The name "Poka-Yoke" means "mistake-proofing." The default state is denial -- builds cannot deploy unless all six gates explicitly pass. A broken linter or network timeout causes build denial, not silent passthrough. The quarantine job enforces accountability: labeling, commenting, and P0 issue creation ensure failures cannot be ignored.

### Data Pipeline (D0 to D1)

D0 (GCS) accepts untrusted raw data. D1 (BigQuery) accepts only schema-validated data. The DCYN library bridges the gap: it validates incoming JSON against the same field specs that define the BigQuery table schema. Three-way schema alignment across `main.tf`, `models.py`, and `dcyn.py` makes accidental drift immediately visible -- any mismatch surfaces as a failed Terraform plan, failed Django migration, or DCYN rejection.

### IAM as Pipeline Guardrails

CEL prefix conditions restrict D0 reads to `raw/` only. Time-bound conditions auto-expire D1 access. RLS filters rows per principal at the storage layer. Each control operates independently -- compromising one does not bypass the others.

---

## Security Layers

| Layer | Control | Enforced By |
|---|---|---|
| 1 | CMEK Encryption | Google KMS |
| 2 | Uniform Bucket ACL | GCS |
| 3 | Public Access Prevention | GCS |
| 4 | Conditional IAM (CEL) | GCP IAM Engine |
| 5 | Row-Level Security | BigQuery |
| 6 | CI/CD Fail-Closed Gate | GitHub Actions |
| 7 | DCYN Binary Validation | Django/Python |
| 8 | Secret Detection | gitleaks |

---

## Quick Start

```bash
# 1. Bootstrap (one-time)
cd terraform/bootstrap && terraform init && terraform apply

# 2. Deploy infrastructure
cd terraform && terraform init && terraform plan -out=tfplan && terraform apply tfplan

# 3. Start Django
cd django_app && pip install -r requirements.txt && python manage.py migrate && python manage.py runserver

# 4. Run tests
cd django_app && python manage.py test onboarding -v 2

# 5. Verify deployment
cd terraform && terraform output verification_commands
```

---

## Prerequisites

- Terraform >= 1.5.0 | Google Cloud SDK | GCP project (Storage, BigQuery, KMS, IAM APIs)
- Python >= 3.11 | Django >= 4.2 | DRF >= 3.15
