# Lakehouse Catalog Access

Demonstrate how Spark client is used to access Databricks Unity Catalog and Microsoft Fabric OneLake.

TODO: Test and update the OSS version of Unity Catalog but not a priority.

## Spark Client

### Configure Java Keystore 

If on an enterprise network that uses intercept certificates, need to update Java keystore to use Spark.

Example commands for adding the certs, on Windows run from Command Prompt as Admin
```
keytool -import -trustcacerts -cacerts -storepass changeit -alias <root-cert-name> -file <root-cert-file>
```

Verify the certs are in the trusted store
```
keytool -list -v --trustcacerts -cacerts -storepass changeit -alias <root-cert-name>
```

### Spark Notebooks

Before running the notebooks, create `_env.py` file updating the `sample_env.py` items

- [OSS Unity Catalog](./unity_catalog_oss.ipynb)
- [Databricks Unity Catalog](./unity_catalog_databricks.ipynb) (Azure or AWS, set by `databricks_cloud` in `_env.py`)
- [Fabric OneLake](./fabric_onelake.ipynb)

The notebooks use [spark_config.py](./spark_config.py) to create Spark Session, and [spark_errors.py](./spark_errors.py) to print catalog REST errors (Unity Catalog, Iceberg REST) as one readable line instead of a Java stack trace

### Python with Databricks CLI

Install Databricks CLI: https://learn.microsoft.com/en-us/azure/databricks/dev-tools/cli/install

Login to Databricks with CLI
```
databricks auth login --profile <profile>
```

Create a token with lifetime (7 days)
```
databricks tokens create --lifetime-seconds (7*24*60*60) --comment "local spark UC" --profile <profile>
```

List the token
```
databricks tokens list --profile <profile>
```

To use the token, set `databricks_unity_catalog_token` in `_env.py`. When it is empty, the code gets an OAuth token from the Databricks CLI login for `databricks_cli_profile`.

Python script using the same token logic (`_env.py` token, else the CLI OAuth token): [Python Databricks Unity Catalog](./unity_catalog_databricks.py)

### Fabric OneLake

OneLake table APIs: https://learn.microsoft.com/en-us/fabric/onelake/table-apis/table-apis-overview

OneLake has two catalog endpoints:

- Iceberg REST catalog, `https://onelake.table.fabric.microsoft.com/iceberg`: Spark reads tables through it with the Iceberg Spark runtime ([spark_config.py](./spark_config.py) `get_onelake_spark_session`). The catalog finds the table; Iceberg's Azure reader then reads the files with your `az login`. OneLake answered table loads that asked for vended credentials with `400 Malformed request` (seen with a OneLake security role), so the session doesn't ask for them.
- Delta API, `https://onelake.table.fabric.microsoft.com/delta`: follows the Unity Catalog REST API, but is read-only metadata (list schemas, list tables, get table) with no credential vending. [onelake_api.py](./onelake_api.py) calls it directly.

Both use a Microsoft Entra token for the `https://storage.azure.com/` audience, which [azure_cli.py](./azure_cli.py) gets from the Azure CLI. Install the Azure CLI and log in:
```
az login
```

For user without an Azure Subscription
```
az login --allow-no-subscriptions  
```

To use pure browser login
```
az login --use-device-code
```

Set the `fabric_*` values in `_env.py` (see `sample_env.py`). `fabric_tenant` is only needed when your account is in more than one tenant; `fabric_onelake_token` overrides the Azure CLI token.

`get_onelake_spark_session` sets `AZURE_TOKEN_CREDENTIALS=AzureCliCredential` (unless already set) so Iceberg's Azure reader uses the `az login` account. Without it, a machine running the Azure Arc agent tries the Arc managed identity first, which fails for non-admin users. Spark's JVM reads the variable when it starts, so if a Spark session was already running, restart the kernel.

#### Delta or Iceberg

Lakehouse tables in OneLake are stored as Delta tables (Parquet files plus a `_delta_log`). The Iceberg view of them is metadata OneLake generates from the Delta log, pointing at the same Parquet files. Both paths read the same data files; they differ in how a client finds the table and gets access to the files.

| | Iceberg REST catalog | Delta API + direct file read |
|---|---|---|
| Finding tables | Full catalog: list, load, get table metadata | Unity Catalog style REST: list schemas and tables, get table (read-only) |
| Access to the files | Iceberg's Azure reader uses your `az login` (vended credentials were rejected with 400 in testing) | Client brings its own: Spark reads `abfss://...onelake...` with hadoop-azure |
| Works with `az login` | Yes | Not in Spark: hadoop-azure needs a service principal or managed identity |
| Fidelity | Translated from Delta; some Delta features may not carry over | Native: exactly what Fabric wrote |
| Delta features (time travel by Delta version, change data feed) | No | Yes |
| Writes | Native Iceberg tables only, not Delta tables | With a Delta writer and write permissions |
| Common clients | Snowflake, DuckDB, PyIceberg, Spark Iceberg | Spark and Databricks reading OneLake paths |

Recommended:

- **Iceberg** as the default for reads with your own login: the catalog finds the tables and OneLake checks your login on every file read, including OneLake security roles. The [Fabric OneLake notebook](./fabric_onelake.ipynb) reads through it.
- **Delta** when a table doesn't show or read correctly through Iceberg, when Delta features are needed, for writes to lakehouse tables, or for automated jobs that already use a service principal.
- The Delta API is useful for discovery either way: its `storage_location` is the path a Delta read would use.

## Configure Self Hosted Unity Catalog

Follow instructions here: https://docs.unitycatalog.io/quickstart/

For self hosted (Quickstart) used WSL

Docker instuctions: https://docs.unitycatalog.io/docker_compose/

If on an enterprise network that uses intercept certificates, need to update the Docker containers to trust those certificates. Reach out to author for example updates to the Dockerfiles.

## Configure Databricks Unity Catalog

Follow instructions here: https://learn.microsoft.com/en-us/azure/databricks/external-access/admin

Access from outside Databricks needs **External data access** enabled on the metastore, and `EXTERNAL USE SCHEMA` (granted explicitly by the catalog owner), `USE CATALOG`, `USE SCHEMA` and `SELECT`.

## REST APIs

Used Postman to test but can also use curl. Example curl command for self hosted catalog

Catalogs
```
curl http://localhost:8080/api/2.1/unity-catalog/catalogs
```

Schemas
```
curl http://localhost:8080/api/2.1/unity-catalog/schemas?catalog_name=unity
```

Tables
```
curl http://localhost:8080'/api/2.1/unity-catalog/tables?catalog_name=unity&schema_name=default'
```

Table
```
curl http://localhost:8080/api/2.1/unity-catalog/tables/unity.default.numbers
```

API documentation
```
http://localhost:8080/docs/#
```
