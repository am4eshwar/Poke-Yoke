# Poka-Yoke: Staging System Integrity Restoration

A comprehensive infrastructure-as-code, CI/CD, and schema validation project that restores system integrity after a security incident where unencrypted API credentials were pushed to application code and a database schema mismatch broke downstream analytics.

---

## Project Structure

```
Poke-Yoke/
├── terraform/                    # Task 1: Secure Staging IaC
│   ├── bootstrap/                # One-time state bucket setup
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── outputs.tf
│   ├── versions.tf               # Provider pinning (~> 5.44)
│   ├── backend.tf                # GCS remote state
│   ├── variables.tf              # Parameterized inputs
│   ├── main.tf                   # D0 bucket, D1 dataset, IAM, RLS
│   ├── outputs.tf                # Resource references + CLI commands
│   └── terraform.tfvars.example  # Example values (copy to .tfvars)
├── .github/workflows/            # Task 2: CI/CD Fail-Closed Gate
│   └── poka-yoke-gate.yml        # (coming next)
├── django_app/                   # Task 3: Schema Validation
│   └── ...                       # (coming next)
├── docs/
│   └── access_model.md           # IAM condition & RLS rationale
├── .gitignore
└── README.md
```

## Quick Start

### 1. Bootstrap the State Bucket (one-time)

```bash
cd terraform/bootstrap
terraform init
terraform apply -var="project_id=poka-yoke-504410"
```

### 2. Deploy Core Infrastructure

```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars
# Edit terraform.tfvars with real values

terraform init
terraform fmt -check
terraform validate
terraform plan -out=tfplan
terraform apply tfplan
```

### 3. Verify Deployment

After `terraform apply`, run the verification commands printed in the output:

```bash
terraform output verification_commands
```

## Security Model

| Layer | Control | Purpose |
|---|---|---|
| 1 | CMEK Encryption | Customer-managed keys (revocable) |
| 2 | Uniform Bucket ACL | No per-object ACLs |
| 3 | Public Access Block | Enforced prevention |
| 4 | Conditional IAM | CEL prefix + time-bound |
| 5 | Row-Level Security | Region-based row filtering |

See [docs/access_model.md](docs/access_model.md) for detailed principal-to-role mapping.

## Prerequisites

- Terraform >= 1.5.0
- Google Cloud SDK (gcloud + bq)
- GCP project with APIs enabled: Storage, BigQuery, KMS, IAM
- Python >= 3.10 (for Task 3)
- Django >= 4.2 + DRF >= 3.15 (for Task 3)
