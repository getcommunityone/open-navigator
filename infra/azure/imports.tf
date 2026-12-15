# The Databricks workspace was made in the portal (June 2026) and is now managed here (#3604).
# These import blocks bring the live resources into state on the first apply after the change;
# afterwards they do nothing and can stay as a record.
import {
  to = azurerm_resource_group.databricks[0]
  id = "/subscriptions/2478d3f4-1db6-4832-88f8-c13f68d6c818/resourceGroups/rg-opennav-prod-eastus-001"
}

import {
  to = azurerm_databricks_workspace.this[0]
  id = "/subscriptions/2478d3f4-1db6-4832-88f8-c13f68d6c818/resourceGroups/rg-opennav-prod-eastus-001/providers/Microsoft.Databricks/workspaces/dbw-opennav-prod-eastus-001"
}
