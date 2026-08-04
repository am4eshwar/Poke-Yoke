# Poka-Yoke Secure Staging — Core Infrastructure

# Local Values

locals {
  # Consistent resource naming: {project}-{env}-{purpose}
  resource_prefix = "${var.project_id}-${var.environment}"

  # Common labels applied to all resources
  common_labels = {
    project     = var.project_id
    environment = var.environment
    managed_by  = "terraform"
    task        = "poka-yoke-staging"
  }
}

# 0. Enable Required APIs

resource "google_project_service" "required_apis" {
  for_each = toset([
    "cloudkms.googleapis.com",
    "bigquery.googleapis.com",
    "iam.googleapis.com",
    "storage.googleapis.com"
  ])

  project            = var.project_id
  service            = each.key
  disable_on_destroy = false
}

# 1. KMS — Customer-Managed Encryption Keys (CMEK)

resource "google_kms_key_ring" "poka_yoke" {
  name     = "${local.resource_prefix}-keyring"
  location = var.region
  project  = var.project_id

  depends_on = [google_project_service.required_apis]
}

resource "google_kms_crypto_key" "data_encryption_key" {
  name            = "${local.resource_prefix}-data-key"
  key_ring        = google_kms_key_ring.poka_yoke.id
  rotation_period = var.kms_key_rotation_period
  purpose         = "ENCRYPT_DECRYPT"

  depends_on = [google_project_service.required_apis]

  lifecycle {
    prevent_destroy = true
  }
}

# Grant the GCS service agent permission to use the CMEK key.
data "google_storage_project_service_account" "gcs_sa" {
  project = var.project_id
}

resource "google_kms_crypto_key_iam_member" "gcs_cmek_access" {
  crypto_key_id = google_kms_crypto_key.data_encryption_key.id
  role          = "roles/cloudkms.cryptoKeyEncrypterDecrypter"
  member        = "serviceAccount:${data.google_storage_project_service_account.gcs_sa.email_address}"
}

# Grant the BigQuery service agent permission to use the CMEK key.
data "google_bigquery_default_service_account" "bq_sa" {
  project = var.project_id
}

resource "google_kms_crypto_key_iam_member" "bq_cmek_access" {
  crypto_key_id = google_kms_crypto_key.data_encryption_key.id
  role          = "roles/cloudkms.cryptoKeyEncrypterDecrypter"
  member        = "serviceAccount:${data.google_bigquery_default_service_account.bq_sa.email}"
}


# 2. D0 — Raw Landing Bucket (Google Cloud Storage)

resource "google_storage_bucket" "d0_raw_landing" {
  name     = "${local.resource_prefix}-${var.bucket_name}"
  location = var.region
  project  = var.project_id

  storage_class = "STANDARD"

  # Access Control
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"

  # Versioning
  versioning {
    enabled = true
  }

  # CMEK Encryption
  encryption {
    default_kms_key_name = google_kms_crypto_key.data_encryption_key.id
  }

  # Lifecycle: transition to Nearline after N days
  lifecycle_rule {
    condition {
      age = var.raw_to_nearline_days
    }
    action {
      type          = "SetStorageClass"
      storage_class = "NEARLINE"
    }
  }

  # Lifecycle: permanent deletion after N days
  lifecycle_rule {
    condition {
      age = var.raw_deletion_days
    }
    action {
      type = "Delete"
    }
  }

  labels = merge(local.common_labels, {
    layer = "d0-raw-landing"
  })

  # CMEK IAM grant must exist before the bucket can use the key
  depends_on = [
    google_kms_crypto_key_iam_member.gcs_cmek_access,
    google_project_service.required_apis
  ]
}


# 3. D1 — Staged/Enforced Dataset (BigQuery)

resource "google_bigquery_dataset" "d1_staged" {
  dataset_id    = var.dataset_id
  friendly_name = "D1 Staged Enforced Dataset"
  description   = "Schema-enforced data layer with RLS policies. Data flows here from D0 Raw Landing after ETL validation."
  location      = var.region
  project       = var.project_id


  # Prevent accidental data loss
  delete_contents_on_destroy = false

  # CMEK encryption for all tables in this dataset
  default_encryption_configuration {
    kms_key_name = google_kms_crypto_key.data_encryption_key.id
  }

  # Access is managed exclusively via google_bigquery_dataset_iam_* resources
  # to prevent state conflicts and support IAM conditions.

  labels = merge(local.common_labels, {
    layer = "d1-staged-enforced"
  })

  depends_on = [
    google_project_service.required_apis,
    google_kms_crypto_key_iam_member.bq_cmek_access
  ]
}


# 4. BigQuery Table — Student Onboarding

resource "google_bigquery_table" "student_onboarding" {
  dataset_id          = google_bigquery_dataset.d1_staged.dataset_id
  table_id            = "student_onboarding"
  project             = var.project_id
  deletion_protection = false

  schema = jsonencode([
    {
      name        = "student_id"
      type        = "STRING"
      mode        = "REQUIRED"
      description = "Unique student identifier (format: STU-XXXXX)"
    },
    {
      name        = "full_name"
      type        = "STRING"
      mode        = "REQUIRED"
      description = "Student full legal name"
    },
    {
      name        = "email"
      type        = "STRING"
      mode        = "REQUIRED"
      description = "Student email address (validated format)"
    },
    {
      name        = "department"
      type        = "STRING"
      mode        = "REQUIRED"
      description = "Academic department code"
    },
    {
      name        = "enrollment_date"
      type        = "DATE"
      mode        = "REQUIRED"
      description = "Date of enrollment (ISO 8601)"
    },
    {
      name        = "gpa"
      type        = "FLOAT64"
      mode        = "NULLABLE"
      description = "Grade point average (0.00 - 4.00)"
    },
    {
      name        = "phone"
      type        = "STRING"
      mode        = "NULLABLE"
      description = "Contact phone number (E.164 format)"
    },
    {
      name        = "address"
      type        = "STRING"
      mode        = "NULLABLE"
      description = "Mailing address"
    },
    {
      name        = "consent_data_processing"
      type        = "BOOLEAN"
      mode        = "REQUIRED"
      description = "DCYN: Student consented to data processing"
    },
    {
      name        = "consent_communications"
      type        = "BOOLEAN"
      mode        = "REQUIRED"
      description = "DCYN: Student consented to communications"
    },
    {
      name        = "region"
      type        = "STRING"
      mode        = "REQUIRED"
      description = "Geographic region (APAC, EMEA, AMER) — used as RLS filter"
    },
    {
      name        = "status"
      type        = "STRING"
      mode        = "REQUIRED"
      description = "Enrollment status (ACTIVE, INACTIVE, GRADUATED, SUSPENDED)"
    },
    {
      name        = "ingested_at"
      type        = "TIMESTAMP"
      mode        = "REQUIRED"
      description = "UTC timestamp of data ingestion into D1"
    }
  ])

  labels = merge(local.common_labels, {
    data_source = "student-onboarding"
  })
}


# 5. Conditional IAM Bindings — CEL Expressions

# 5a. D0 Bucket — Resource-Name Prefix Condition

resource "google_storage_bucket_iam_member" "data_engineer_raw_prefix" {
  bucket = google_storage_bucket.d0_raw_landing.name
  role   = "roles/storage.objectViewer"
  member = "user:${var.data_engineer_group}"

  condition {
    title       = "restrict_to_raw_prefix"
    description = "Only allow read access to objects under the raw/ prefix in D0"
    expression  = "resource.name.startsWith(\"projects/_/buckets/${google_storage_bucket.d0_raw_landing.name}/objects/raw/\")"
  }
}

# 5b. D1 Dataset — IAM Roles

resource "google_bigquery_dataset_iam_member" "data_engineer_writer" {
  dataset_id = google_bigquery_dataset.d1_staged.dataset_id
  project    = var.project_id
  role       = "roles/bigquery.dataEditor"
  member     = "user:${var.data_engineer_group}"
}

resource "google_bigquery_dataset_iam_member" "analytics_time_bound" {
  dataset_id = google_bigquery_dataset.d1_staged.dataset_id
  project    = var.project_id
  role       = "roles/bigquery.dataViewer"
  member     = "user:${var.analytics_sa_email}"

  condition {
    title       = "time_bound_analytics_access"
    description = "Analytics SA access expires on ${var.iam_expiry_date}"
    expression  = "request.time < timestamp(\"${var.iam_expiry_date}\")"
  }
}


# 6. Row-Level Security (RLS) — BigQuery

# 6a. APAC Region Filter

resource "google_bigquery_row_access_policy" "apac_region_filter" {
  provider         = google-beta
  project          = var.project_id
  dataset_id       = google_bigquery_dataset.d1_staged.dataset_id
  table_id         = google_bigquery_table.student_onboarding.table_id
  policy_id        = "apac_region_filter"
  filter_predicate = "region = 'APAC'"
  grantees         = ["user:${var.analyst_apac_group}"]
}

# 6b. Data Engineer — Unfiltered Access

resource "google_bigquery_row_access_policy" "data_engineer_full_access" {
  provider         = google-beta
  project          = var.project_id
  dataset_id       = google_bigquery_dataset.d1_staged.dataset_id
  table_id         = google_bigquery_table.student_onboarding.table_id
  policy_id        = "data_engineer_full_access"
  filter_predicate = "TRUE"
  grantees         = ["user:${var.data_engineer_group}"]
}
