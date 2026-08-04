# ============================================================
# Example Variable Values
# ============================================================
# Copy this file to terraform.tfvars and fill in real values.
# NEVER commit terraform.tfvars — it is in .gitignore.
#
#   cp terraform.tfvars.example terraform.tfvars
# ============================================================

project_id  = "poka-yoke-504410"
region      = "asia-south1"
environment = "staging"

# D0 Raw Landing Bucket (will be prefixed: {project}-{env}-{name})
bucket_name = "d0-raw-landing"

# D1 Staged/Enforced BigQuery Dataset
dataset_id = "d1_staged_enforced"

# IAM Principals — replace with your actual groups/service accounts
data_engineer_group = "amreshwar48@gmail.com"
analytics_sa_email  = "amreshwar48@gmail.com"
analyst_apac_group  = "amreshwar48@gmail.com"

# Time-bound IAM condition expiry (ISO 8601)
iam_expiry_date = "2027-01-01T00:00:00Z"

# CMEK key rotation period (90 days in seconds)
kms_key_rotation_period = "7776000s"

# Lifecycle rules for D0 bucket
raw_to_nearline_days = 90
raw_deletion_days    = 365
