# GCS Remote State Backend

terraform {
  backend "gcs" {
    bucket = "poka-yoke-504410-tfstate"
    prefix = "staging/poka-yoke"
  }
}
