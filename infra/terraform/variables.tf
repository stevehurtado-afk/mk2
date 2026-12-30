variable "project_id" {
  description = "Google Cloud project ID for deploying MK2 Kombat Coach."
  type        = string
}

variable "region" {
  description = "Primary Google Cloud region (e.g., us-central1)."
  type        = string
  default     = "us-central1"
}

variable "environment" {
  description = "Deployment environment label (dev, staging, prod)."
  type        = string
  default     = "dev"
}

variable "container_image" {
  description = "Container image URI in Artifact Registry for the Cloud Run ADK API server."
  type        = string
  default     = "us-central1-docker.pkg.dev/YOUR_PROJECT_ID/mk2-kombat-coach/agent:latest"
}

variable "enable_cloud_dlp" {
  description = "Enable Google Cloud DLP (Sensitive Data Protection) active PII scrubbing."
  type        = bool
  default     = true
}
