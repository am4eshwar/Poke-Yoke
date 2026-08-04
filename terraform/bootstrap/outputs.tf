# Bootstrap Outputs

output "state_bucket_name" {
  description = "Name of the GCS bucket created for Terraform remote state"
  value       = google_storage_bucket.terraform_state.name
}

output "state_bucket_url" {
  description = "gsutil URI of the state bucket"
  value       = google_storage_bucket.terraform_state.url
}

output "state_bucket_self_link" {
  description = "Self-link of the state bucket (for IAM references)"
  value       = google_storage_bucket.terraform_state.self_link
}
