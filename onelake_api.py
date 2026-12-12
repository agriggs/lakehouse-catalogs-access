"""
Calls to the OneLake table API for Delta, which follows the Unity Catalog REST API.
It is read-only metadata (list schemas, list tables, get table) and does not vend storage credentials,
so Spark reads go through the OneLake Iceberg REST catalog instead (spark_config.get_onelake_spark_session).
"""
import json
import logging
import urllib.error
import urllib.parse
import urllib.request

logger = logging.getLogger(__name__)

ONELAKE_DELTA_URL = "https://onelake.table.fabric.microsoft.com/delta"


class OneLakeDeltaApi:
    def __init__(self, workspace, item, token, base_url=ONELAKE_DELTA_URL):
        """
        :param workspace: Workspace name (no special characters) or workspace ID.
        :param item: Item name with its type, e.g. "MyLakehouse.Lakehouse", or the item ID. It is also the catalog name.
        :param token: Microsoft Entra token for the https://storage.azure.com/ audience.
        """
        self.catalog = item
        self.token = token
        self.root = f"{base_url}/{urllib.parse.quote(workspace)}/{urllib.parse.quote(item)}/api/2.1/unity-catalog"

    def _get(self, path, **params):
        url = f"{self.root}/{path}"
        if params:
            url += "?" + urllib.parse.urlencode(params)
        logger.info(f"GET {url}")
        request = urllib.request.Request(url, headers={"Authorization": f"Bearer {self.token}"})
        try:
            with urllib.request.urlopen(request) as response:
                return json.load(response)
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")
            raise Exception(f"OneLake Delta API error HTTP {e.code} for {url}: {body}") from None

    def list_schemas(self):
        return self._get("schemas", catalog_name=self.catalog).get("schemas", [])

    def list_tables(self, schema):
        return self._get("tables", catalog_name=self.catalog, schema_name=schema).get("tables", [])

    def get_table(self, schema, table):
        full_name = f"{self.catalog}.{schema}.{table}"
        return self._get(f"tables/{urllib.parse.quote(full_name)}")
