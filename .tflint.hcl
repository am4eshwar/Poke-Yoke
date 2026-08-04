# TFLint Configuration

plugin "google" {
  enabled = true
  version = "0.27.1"
  source  = "github.com/terraform-linters/tflint-ruleset-google"
}

# Built-in Rules

config {
  # Scan submodules (e.g., terraform/bootstrap/)
  call_module_type = "local"
}

# Enforce consistent naming conventions
rule "terraform_naming_convention" {
  enabled = true
}

# Require descriptions on all variables
rule "terraform_documented_variables" {
  enabled = true
}

# Require descriptions on all outputs
rule "terraform_documented_outputs" {
  enabled = true
}

# Flag unused variables and data sources
rule "terraform_unused_declarations" {
  enabled = true
}

# Enforce consistent type declarations
rule "terraform_typed_variables" {
  enabled = true
}

# Flag deprecated syntax and interpolation
rule "terraform_deprecated_interpolation" {
  enabled = true
}

# Require terraform blocks to include required_version
rule "terraform_required_version" {
  enabled = true
}

# Require terraform blocks to include required_providers
rule "terraform_required_providers" {
  enabled = true
}

# Flag redundant equals signs in blocks
rule "terraform_standard_module_structure" {
  enabled = true
}
