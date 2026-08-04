# Bootstrap Variables

variable "project_id" {
  description = "GCP project ID for the Terraform state bucket"
  type        = string
  default     = "poka-yoke-504410"

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{4,28}[a-z0-9]$", var.project_id))
    error_message = "Project ID must be 6-30 chars: lowercase letters, digits, hyphens."
  }
}

variable "region" {
  description = "GCP region for the state bucket"
  type        = string
  default     = "asia-south1"
}
