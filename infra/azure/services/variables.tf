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

variable "custom_email_domain_verified" {
  description = "True once Domain, SPF, DKIM and DKIM2 show Verified for the custom email domain. Azure refuses to link an unverified domain, so the link and the support sender wait for this."
  type        = bool
  default     = false
}

variable "agilenav_image" {
  description = "The admin app's image in the registry, as repository:tag (e.g. agile-navigator:2026-12-15). Empty creates nothing for the admin app (#3634)."
  type        = string
  default     = ""
}

variable "agilenav_owner_object_id" {
  description = "The owner's Entra user object id (az ad signed-in-user show --query id -o tsv): the one account the admin app lets in. Empty means whoever runs the apply (#3634)."
  type        = string
  default     = ""
}

variable "agilenav_public" {
  description = "True puts the admin app on the internet. Keep false until its Microsoft sign-in is attached and checked (#3634)."
  type        = bool
  default     = false
}

variable "discover_offload_image" {
  description = "Container image in ACR for the Discover website-read worker, as repository:tag. Empty creates none of the Discover offload resources (#4687, #5062)."
  type        = string
  default     = ""
}

variable "discover_offload_parallelism" {
  description = "Parallel replicas per manual Discover offload job execution (#4687)."
  type        = number
  default     = 4
}
