# Outputs

# KMS

output "kms_key_ring_id" {
  description = "KMS keyring ID"
  value       = google_kms_key_ring.poka_yoke.id
}

output "kms_crypto_key_id" {
  description = "KMS crypto key ID used for CMEK encryption"
  value       = google_kms_crypto_key.data_encryption_key.id
}

# D0 Raw Landing Bucket

output "d0_bucket_name" {
  description = "Name of the D0 Raw Landing GCS bucket"
  value       = google_storage_bucket.d0_raw_landing.name
}

output "d0_bucket_url" {
  description = "gsutil URI for the D0 bucket"
  value       = google_storage_bucket.d0_raw_landing.url
}

output "d0_bucket_self_link" {
  description = "Self-link of the D0 bucket"
  value       = google_storage_bucket.d0_raw_landing.self_link
}

# D1 Staged/Enforced Dataset

output "d1_dataset_id" {
  description = "BigQuery dataset ID for D1"
  value       = google_bigquery_dataset.d1_staged.dataset_id
}

output "d1_dataset_self_link" {
  description = "Self-link of the D1 dataset"
  value       = google_bigquery_dataset.d1_staged.self_link
}

output "d1_dataset_full_id" {
  description = "Fully qualified dataset ID (project:dataset)"
  value       = "${var.project_id}:${google_bigquery_dataset.d1_staged.dataset_id}"
}

# Student Onboarding Table

output "student_onboarding_table_id" {
  description = "Fully qualified table ID for student onboarding"
  value       = "${var.project_id}:${google_bigquery_dataset.d1_staged.dataset_id}.${google_bigquery_table.student_onboarding.table_id}"
}

# Verification Commands (for operators)

output "verification_commands" {
  description = "CLI commands to verify resources were created correctly"
  value       = <<-EOT

    # Verify D0 Bucket
    gcloud storage buckets describe gs://${google_storage_bucket.d0_raw_landing.name} --format="yaml(uniform_bucket_level_access, public_access_prevention, versioning, encryption)"

    # Verify D1 Dataset ACLs
    bq show --format=prettyjson ${var.project_id}:${google_bigquery_dataset.d1_staged.dataset_id}

    # Verify RLS Policies
    bq ls --row_access_policies ${var.project_id}:${google_bigquery_dataset.d1_staged.dataset_id}.${google_bigquery_table.student_onboarding.table_id}

    # Verify IAM Conditions on Bucket
    gcloud storage buckets get-iam-policy gs://${google_storage_bucket.d0_raw_landing.name} --format=json

    # Verify KMS Key
    gcloud kms keys describe ${google_kms_crypto_key.data_encryption_key.name} --keyring=${google_kms_key_ring.poka_yoke.name} --location=${var.region} --format="yaml(purpose, rotationPeriod, primary.state)"

  EOT
}
