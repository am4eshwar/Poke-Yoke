# Bootstrap Configuration — One-Time Setup

terraform {
  required_version = ">= 1.5.0"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 7.0"
    }
  }

  # Intentionally local state — this is a one-shot bootstrap.
}

provider "google" {
  project = var.project_id
  region  = var.region
}

# GCS Bucket for Terraform Remote State
resource "google_storage_bucket" "terraform_state" {
  name     = "${var.project_id}-tfstate"
  location = var.region
  project  = var.project_id

  storage_class               = "STANDARD"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"

  versioning {
    enabled = true
  }

  labels = {
    purpose    = "terraform-state"
    managed_by = "bootstrap"
  }

  # Prevent accidental destruction of the state bucket.
  lifecycle {
    prevent_destroy = true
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
