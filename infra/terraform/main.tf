locals {
  service_name = "mk2-kombat-coach-${var.environment}"
  required_apis = toset([
    "aiplatform.googleapis.com",
    "artifactregistry.googleapis.com",
    "cloudbuild.googleapis.com",
    "cloudtrace.googleapis.com",
    "dlp.googleapis.com",
    "logging.googleapis.com",
    "run.googleapis.com",
    "secretmanager.googleapis.com",
    "sqladmin.googleapis.com",
  ])
  runtime_sa_roles = toset([
    "roles/aiplatform.user",
    "roles/cloudsql.client",
    "roles/cloudtrace.agent",
    "roles/dlp.user",
    "roles/logging.logWriter",
    "roles/secretmanager.secretAccessor",
  ])
}

resource "google_project_service" "required" {
  for_each           = local.required_apis
  project            = var.project_id
  service            = each.value
  disable_on_destroy = false
}

# Dedicated least-privilege runtime service account
resource "google_service_account" "agent_runtime" {
  account_id   = "mk2-coach-sa-${var.environment}"
  display_name = "MK2 Kombat Coach Runtime Service Account (${var.environment})"
  depends_on   = [google_project_service.required]
}

resource "google_project_iam_member" "agent_runtime_roles" {
  for_each = local.runtime_sa_roles
  project  = var.project_id
  role     = each.value
  member   = "serviceAccount:${google_service_account.agent_runtime.email}"
}

# Artifact Registry repository for container images
resource "google_artifact_registry_repository" "agent_images" {
  location      = var.region
  repository_id = "mk2-kombat-coach"
  description   = "Container images for the MK2 Kombat Coach ADK agent."
  format        = "DOCKER"
  depends_on    = [google_project_service.required]
}

# Staging bucket for Vertex AI Agent Engine deployment packages
resource "google_storage_bucket" "agent_staging" {
  name                        = "${var.project_id}-mk2-coach-staging-${var.environment}"
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"

  versioning {
    enabled = true
  }

  depends_on = [google_project_service.required]
}

# Secret Manager containers (secret versions are populated out-of-band, never in Terraform state)
resource "google_secret_manager_secret" "session_db_url" {
  secret_id = "mk2-session-db-url"

  replication {
    auto {}
  }

  depends_on = [google_project_service.required]
}

resource "google_secret_manager_secret" "gemini_api_key" {
  secret_id = "mk2-gemini-api-key"

  replication {
    auto {}
  }

  depends_on = [google_project_service.required]
}

# Cloud Run v2 ADK API server with Cloud Trace, Cloud Logging, DLP, and Secret Manager injection
resource "google_cloud_run_v2_service" "mk2_coach" {
  name     = local.service_name
  location = var.region
  ingress  = "INGRESS_TRAFFIC_ALL"

  template {
    service_account = google_service_account.agent_runtime.email

    scaling {
      min_instance_count = 0
      max_instance_count = 5
    }

    containers {
      image = var.container_image

      ports {
        container_port = 8080
      }

      env {
        name  = "GOOGLE_CLOUD_PROJECT"
        value = var.project_id
      }
      env {
        name  = "GOOGLE_CLOUD_LOCATION"
        value = var.region
      }
      env {
        name  = "GOOGLE_GENAI_USE_VERTEXAI"
        value = "TRUE"
      }
      env {
        name  = "ENABLE_CLOUD_LOGGING"
        value = "true"
      }
      env {
        name  = "ENABLE_CLOUD_TRACE"
        value = "true"
      }
      env {
        name  = "ENABLE_CLOUD_DLP"
        value = tostring(var.enable_cloud_dlp)
      }
      env {
        name = "MK2_SESSION_DB_URL"
        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.session_db_url.secret_id
            version = "latest"
          }
        }
      }
    }
  }

  depends_on = [
    google_project_iam_member.agent_runtime_roles,
    google_secret_manager_secret.session_db_url,
  ]
}
