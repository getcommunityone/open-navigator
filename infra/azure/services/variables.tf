variable "location" {
  description = "Azure region for every resource."
  type        = string
  default     = "eastus"
}

variable "tags" {
  description = "Tags on every resource."
  type        = map(string)
  default = {
    project        = "open-navigator"
    env            = "prod"
    managed_by     = "terraform"
    owner_decision = "2026-12-14"
    issue          = "3570"
  }
}

variable "custom_email_domain" {
  description = "Domain the weekly paper and alerts are sent from, once its DNS records are added."
  type        = string
  default     = "communityone.com"
}
