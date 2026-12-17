# Launch services (#3570): storage for meeting audio and crawl results, Key Vault, email (Azure
# Communication Services), Log Analytics and the Container Apps environment. Since #3604 they are a
# module of this one root, so a single `terraform apply` here deploys everything.
module "services" {
  source = "./services"

  custom_email_domain_verified = var.custom_email_domain_verified
  agilenav_image               = var.agilenav_image
  agilenav_owner_object_id     = var.agilenav_owner_object_id
  agilenav_public              = var.agilenav_public
}
