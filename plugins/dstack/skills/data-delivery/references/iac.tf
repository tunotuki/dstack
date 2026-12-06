# Terraform starting point for data-delivery's environments on BigQuery: datasets, the CI and deploy service
# accounts with their roles, keyless auth from GitHub Actions through Workload Identity Federation, and the bucket
# that holds production's dbt manifest. Validated with `terraform validate` (hashicorp/google provider 7.x); never
# applied. `terraform apply` creates IAM bindings and service accounts in real projects: a production change.

terraform {
  required_version = ">= 1.6"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 7.0"
    }
  }
}

variable "prod_project" {
  type        = string
  description = "Project that holds production datasets and runs the deploy's jobs."
}

variable "ci_project" {
  type        = string
  description = "Project where CI creates its ci_pr_<number> datasets and runs its jobs."
}

variable "github_repository" {
  type        = string
  description = "owner/name of the repository whose workflows may act as the service accounts."
}

variable "location" {
  type    = string
  default = "US"
}

data "google_project" "prod" {
  project_id = var.prod_project
}

# ------------------------------------------------------------------ datasets dbt writes; dbt creates only tables
resource "google_bigquery_dataset" "analytics" {
  project                    = var.prod_project
  dataset_id                 = "analytics"
  location                   = var.location
  max_time_travel_hours      = 168 # 7 days, the most time travel allows; see data-delivery, section 7
  delete_contents_on_destroy = false
}

# ------------------------------------------------------------------ service accounts
resource "google_service_account" "ci" {
  project      = var.ci_project
  account_id   = "dbt-ci"
  display_name = "dbt CI: writes ci_ datasets, reads production"
}

resource "google_service_account" "deploy" {
  project      = var.prod_project
  account_id   = "dbt-deploy"
  display_name = "dbt deploy: the only principal that writes production"
}

# CI: create datasets and run jobs in the CI project (BigQuery User owns the datasets it creates), read production.
resource "google_project_iam_member" "ci_bigquery_user" {
  project = var.ci_project
  role    = "roles/bigquery.user"
  member  = "serviceAccount:${google_service_account.ci.email}"
}

resource "google_bigquery_dataset_iam_member" "ci_reads_analytics" {
  project    = var.prod_project
  dataset_id = google_bigquery_dataset.analytics.dataset_id
  role       = "roles/bigquery.dataViewer"
  member     = "serviceAccount:${google_service_account.ci.email}"
}

# Deploy: run jobs in production and write the production dataset. Add a custom role with
# bigquery.tables.setIamPolicy if models carry dbt grants (data-protection, section 2).
resource "google_project_iam_member" "deploy_job_user" {
  project = var.prod_project
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${google_service_account.deploy.email}"
}

resource "google_bigquery_dataset_iam_member" "deploy_writes_analytics" {
  project    = var.prod_project
  dataset_id = google_bigquery_dataset.analytics.dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = "serviceAccount:${google_service_account.deploy.email}"
}

# ------------------------------------------------------------------ the deployed manifest
resource "google_storage_bucket" "dbt_state" {
  project                     = var.prod_project
  name                        = "${var.prod_project}-dbt-state"
  location                    = var.location
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  versioning {
    enabled = true # an earlier manifest can be restored after a bad publish
  }
}

resource "google_storage_bucket_iam_member" "ci_reads_state" {
  bucket = google_storage_bucket.dbt_state.name
  role   = "roles/storage.objectViewer"
  member = "serviceAccount:${google_service_account.ci.email}"
}

resource "google_storage_bucket_iam_member" "deploy_writes_state" {
  bucket = google_storage_bucket.dbt_state.name
  role   = "roles/storage.objectUser"
  member = "serviceAccount:${google_service_account.deploy.email}"
}

# ------------------------------------------------------------------ keyless auth from GitHub Actions
resource "google_iam_workload_identity_pool" "github" {
  project                   = var.prod_project
  workload_identity_pool_id = "github"
  display_name              = "GitHub Actions"
}

resource "google_iam_workload_identity_pool_provider" "github" {
  project                            = var.prod_project
  workload_identity_pool_id          = google_iam_workload_identity_pool.github.workload_identity_pool_id
  workload_identity_pool_provider_id = "github-oidc"
  attribute_mapping = {
    "google.subject"       = "assertion.sub"
    "attribute.repository" = "assertion.repository"
  }
  # Tokens from any other repository are refused before any role is checked.
  attribute_condition = "assertion.repository == \"${var.github_repository}\""
  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com"
  }
}

locals {
  pool = "projects/${data.google_project.prod.number}/locations/global/workloadIdentityPools/${google_iam_workload_identity_pool.github.workload_identity_pool_id}"
}

# Any workflow run of the repository may act as the CI account.
resource "google_service_account_iam_member" "ci_from_github" {
  service_account_id = google_service_account.ci.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/${local.pool}/attribute.repository/${var.github_repository}"
}

# Only jobs that run in the repository's `production` environment may act as the deploy account.
resource "google_service_account_iam_member" "deploy_from_production_environment" {
  service_account_id = google_service_account.deploy.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principal://iam.googleapis.com/${local.pool}/subject/repo:${var.github_repository}:environment:production"
}

output "workload_identity_provider" {
  value = google_iam_workload_identity_pool_provider.github.name
}

output "ci_service_account" {
  value = google_service_account.ci.email
}

output "deploy_service_account" {
  value = google_service_account.deploy.email
}
