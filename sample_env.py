# Databricks CLI profile to use for authentication.
databricks_cli_profile = ""

# Databricks Unity Catalog configuration.
# Cloud the Databricks workspace runs on: "azure" or "aws".
databricks_cloud = "azure"
# Databricks workspace URL, without a path: the Unity Catalog client adds /api/2.1/unity-catalog itself.
# e.g. https://adb-1234567890123456.7.azuredatabricks.net
databricks_unity_catalog_url = ""
# Token is obtained in code through Databricks CLI, but can also provide here for longer-lived HTTP Access Token.
databricks_unity_catalog_token = ""

# Name of the catalog.
databricks_unity_catalog = ""
# Name of the schema within the catalog.
databricks_unity_catalog_schema = ""

# Fabric OneLake configuration (OneLake table APIs).
# Token is obtained in code through the Azure CLI (az login); set here to use a token you got another way.
fabric_onelake_token = ""

# Optional tenant ID or domain for the Azure CLI token. Only needed when your account is in more than one tenant.
# Find it in the Fabric portal: ? (Help & support) > About Fabric. The Tenant URL ends in ctid=<tenant-id>.
# Or from the command line: az account show --query tenantId -o tsv
fabric_tenant = ""

# Workspace and lakehouse, as names or as IDs.
# Names: open the lakehouse, click ... next to Tables > Properties. The ABFS path shows both names:
#   abfss://<workspace-name>@onelake.dfs.fabric.microsoft.com/<lakehouse-name>.Lakehouse/Tables
#   Names only work without special characters (spaces count); otherwise use IDs.
# IDs: open the lakehouse and read them from the browser address bar:
#   https://app.fabric.microsoft.com/groups/<workspace-id>/lakehouses/<lakehouse-id>
# Workspace name or workspace ID.
fabric_workspace = ""
# Lakehouse name with its type, e.g. "MyLakehouse.Lakehouse", or the lakehouse ID. OneLake uses it as the catalog name.
fabric_lakehouse = ""

# Schema within the lakehouse. In the lakehouse explorer, expand Tables:
# - Lakehouse with schemas: the schemas are the folders under Tables ("dbo" is the default).
# - Lakehouse without schemas (tables directly under Tables): leave as "dbo", the fixed schema OneLake shows.
fabric_schema = "dbo"

# TODO: Test OSS Unity Catalog configuration.
oss_unity_catalog_url = ""
oss_unity_catalog = ""
oss_unity_catalog_admin_token = ""