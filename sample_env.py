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
databricks_unity_catalog_schema = "govcontracting"

# TODO: Test OSS Unity Catalog configuration.
oss_unity_catalog_url = ""
oss_unity_catalog = ""
oss_unity_catalog_admin_token = ""