output "service_account_email" {
  description = "Least-privilege runtime service account email."
  value       = google_service_account.agent_runtime.email
}

output "staging_bucket_url" {
  description = "GCS staging bucket URI for Vertex AI Agent Engine."
  value       = "gs://${google_storage_bucket.agent_staging.name}"
}

output "cloud_run_service_url" {
  description = "Deployed Cloud Run ADK service URL."
  value       = google_cloud_run_v2_service.mk2_coach.uri
}

output "artifact_registry_repo" {
  description = "Artifact Registry Docker repository path."
  value       = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.agent_images.repository_id}"
}
