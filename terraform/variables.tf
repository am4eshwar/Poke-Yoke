# Input Variables

# Project & Environment

variable "project_id" {
  description = "GCP project ID where resources are provisioned"
  type        = string

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{4,28}[a-z0-9]$", var.project_id))
    error_message = "Project ID must be 6-30 chars: lowercase letters, digits, hyphens."
  }
}

variable "region" {
  description = "GCP region for all resources"
  type        = string
  default     = "asia-south1"

  validation {
    condition     = can(regex("^[a-z]+-[a-z]+[0-9]$", var.region))
    error_message = "Region must be a valid GCP region (e.g., asia-south1, us-central1)."
  }
}

variable "environment" {
  description = "Deployment environment — controls naming and policies"
  type        = string
  default     = "staging"

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "Environment must be one of: dev, staging, prod."
  }
}

# D0 Raw Landing Bucket

variable "bucket_name" {
  description = "Suffix for the D0 Raw Landing GCS bucket (prefixed with project_id-environment)"
  type        = string
  default     = "d0-raw-landing"

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,58}[a-z0-9]$", var.bucket_name))
    error_message = "Bucket name suffix must be 4-60 chars: lowercase letters, digits, hyphens."
  }
}

# D1 Staged/Enforced Dataset

variable "dataset_id" {
  description = "BigQuery dataset ID for D1 Staged/Enforced layer"
  type        = string
  default     = "d1_staged_enforced"
}


# IAM Principals

variable "data_engineer_group" {
  description = "Google Group email for data engineers (gets WRITER on D1, scoped viewer on D0)"
  type        = string

  validation {
    condition     = can(regex("^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\\.[a-zA-Z]{2,}$", var.data_engineer_group))
    error_message = "Must be a valid email address."
  }
}

variable "analytics_sa_email" {
  description = "Service account email for downstream analytics (gets time-bound READER on D1)"
  type        = string

  validation {
    condition     = can(regex("^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\\.[a-zA-Z]{2,}$", var.analytics_sa_email))
    error_message = "Must be a valid service account email."
  }
}

variable "analyst_apac_group" {
  description = "Google Group email for APAC analysts (gets RLS-filtered view of student_onboarding table)"
  type        = string

  validation {
    condition     = can(regex("^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\\.[a-zA-Z]{2,}$", var.analyst_apac_group))
    error_message = "Must be a valid email address."
  }
}

# Security & Encryption

variable "iam_expiry_date" {
  description = "ISO 8601 timestamp for time-bound IAM condition expiry (CEL expression)"
  type        = string
  default     = "2027-01-01T00:00:00Z"

  validation {
    condition     = can(regex("^\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}Z$", var.iam_expiry_date))
    error_message = "Must be ISO 8601 format: YYYY-MM-DDTHH:MM:SSZ."
  }
}

variable "kms_key_rotation_period" {
  description = "Automatic rotation period for the CMEK crypto key (in seconds, minimum 86400s)"
  type        = string
  default     = "7776000s" # 90 days

  validation {
    condition     = can(regex("^[0-9]+s$", var.kms_key_rotation_period))
    error_message = "Must be a duration in seconds, e.g., '7776000s'."
  }
}

# Lifecycle & Retention

variable "raw_to_nearline_days" {
  description = "Days before transitioning raw objects to Nearline storage class"
  type        = number
  default     = 90

  validation {
    condition     = var.raw_to_nearline_days >= 30
    error_message = "Nearline transition must be at least 30 days."
  }
}

variable "raw_deletion_days" {
  description = "Days before permanently deleting raw objects"
  type        = number
  default     = 365

  validation {
    condition     = var.raw_deletion_days >= 180
    error_message = "Deletion policy must be at least 180 days."
  }
}
