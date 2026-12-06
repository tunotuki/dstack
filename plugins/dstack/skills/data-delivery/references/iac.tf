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

variable "source_project" {
  type        = string
  default     = null
  description = "Project that holds the source (raw) datasets dbt reads; defaults to prod_project."
}

variable "source_datasets" {
  type        = list(string)
  default     = ["raw"]
  description = "Source datasets the dbt project's sources read. CI and deploy both build from them."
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

# Source datasets are loaded by the ingestion pipeline, not by dbt; they are read here, not declared.
locals {
  source_project = coalesce(var.source_project, var.prod_project)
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

# CI and deploy both read the sources: a pull request that changes a staging model builds it from source() (there
# is no unchanged parent to defer to), the verify skill builds the whole project from sources, and the deploy
# builds production from them.
resource "google_bigquery_dataset_iam_member" "ci_reads_sources" {
  for_each   = toset(var.source_datasets)
  project    = local.source_project
  dataset_id = each.value
  role       = "roles/bigquery.dataViewer"
  member     = "serviceAccount:${google_service_account.ci.email}"
}

resource "google_bigquery_dataset_iam_member" "deploy_reads_sources" {
  for_each   = toset(var.source_datasets)
  project    = local.source_project
  dataset_id = each.value
  role       = "roles/bigquery.dataViewer"
  member     = "serviceAccount:${google_service_account.deploy.email}"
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
# Two pools. A principal is named by its pool, not by the provider that admitted it, so a binding on the deploy
# account to a subject in a shared pool would also match a token the CI provider admitted. The deploy pool's
# provider admits a token only from the repository's main branch in its production environment, and only that
# pool may act as the deploy account.
#
# A job that names an environment gets the subject repo:<owner>/<repo>:environment:<name>, which carries no
# branch, and an environment allows every branch by default. So also restrict the GitHub environment
# `production` to the main branch (Settings > Environments > production > Deployment branches and tags >
# Selected branches and tags > main); private repositories need GitHub Pro, Team, or Enterprise for that.
# The ref condition below holds either way.
resource "google_iam_workload_identity_pool" "github" {
  project                   = var.prod_project
  workload_identity_pool_id = "github"
  display_name              = "GitHub Actions: CI"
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

resource "google_iam_workload_identity_pool" "github_deploy" {
  project                   = var.prod_project
  workload_identity_pool_id = "github-deploy"
  display_name              = "GitHub Actions: deploy from main"
}

resource "google_iam_workload_identity_pool_provider" "github_deploy" {
  project                            = var.prod_project
  workload_identity_pool_id          = google_iam_workload_identity_pool.github_deploy.workload_identity_pool_id
  workload_identity_pool_provider_id = "github-oidc"
  attribute_mapping = {
    "google.subject"       = "assertion.sub"
    "attribute.repository" = "assertion.repository"
    "attribute.ref"        = "assertion.ref"
  }
  # Only a job in the production environment, running on main, of this repository. The subject names the
  # environment; the ref names the branch the workflow ran on (refs/pull/<n>/merge for a pull request).
  attribute_condition = join(" && ", [
    "assertion.repository == \"${var.github_repository}\"",
    "assertion.sub == \"repo:${var.github_repository}:environment:production\"",
    "assertion.ref == \"refs/heads/main\"",
  ])
  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com"
  }
}

locals {
  pool        = "projects/${data.google_project.prod.number}/locations/global/workloadIdentityPools/${google_iam_workload_identity_pool.github.workload_identity_pool_id}"
  deploy_pool = "projects/${data.google_project.prod.number}/locations/global/workloadIdentityPools/${google_iam_workload_identity_pool.github_deploy.workload_identity_pool_id}"
}

# Any workflow run of the repository may act as the CI account.
resource "google_service_account_iam_member" "ci_from_github" {
  service_account_id = google_service_account.ci.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/${local.pool}/attribute.repository/${var.github_repository}"
}

# Only identities the deploy pool admitted (main, production environment) may act as the deploy account.
resource "google_service_account_iam_member" "deploy_from_main_production" {
  service_account_id = google_service_account.deploy.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/${local.deploy_pool}/attribute.repository/${var.github_repository}"
}

output "workload_identity_provider" {
  value       = google_iam_workload_identity_pool_provider.github.name
  description = "GCP_WIF_PROVIDER for dbt-ci.yml."
}

output "deploy_workload_identity_provider" {
  value       = google_iam_workload_identity_pool_provider.github_deploy.name
  description = "GCP_WIF_DEPLOY_PROVIDER for dbt-deploy.yml."
}

output "ci_service_account" {
  value = google_service_account.ci.email
}

output "deploy_service_account" {
  value = google_service_account.deploy.email
}
