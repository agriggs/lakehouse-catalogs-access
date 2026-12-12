import logging
import os
from importlib.metadata import version

import pyspark
from pyspark import SparkContext
from pyspark.sql import SparkSession

logger = logging.getLogger(__name__)

# Versions of pyspark and delta-spark come from pyproject.toml, so the jars below always match them.
# Maven jars that have no Python package are pinned here.
SPARK_MINOR = ".".join(pyspark.__version__.split(".")[:2])  # e.g. "4.1"
DELTA_VERSION = version("delta-spark")
UNITY_CATALOG_SPARK_VERSION = "0.8.0"
HADOOP_VERSION = "3.4.2"  # must match the hadoop-client-*.jar bundled: ls .venv/lib/site-packages/pyspark/jars/hadoop-client-*.jar

# Spark 4.x is Scala 2.13 only
BASE_PACKAGES = [
    f"io.delta:delta-spark_{SPARK_MINOR}_2.13:{DELTA_VERSION}",
    f"io.unitycatalog:unitycatalog-spark_{SPARK_MINOR}_2.13:{UNITY_CATALOG_SPARK_VERSION}",  # per-Spark-version artifact since UC 0.5.0
]

# Storage connectors used to read table files with the credentials Unity Catalog vends
CLOUD_PACKAGES = {
    "azure": [f"org.apache.hadoop:hadoop-azure:{HADOOP_VERSION}"],  # abfss://
    "aws": [f"org.apache.hadoop:hadoop-aws:{HADOOP_VERSION}"],      # s3:// (pulls in the ~560 MB AWS SDK bundle on first run)
}

# Iceberg REST catalog (Fabric OneLake). The Azure bundle adds ADLSFileIO for abfss:// files on OneLake.
ICEBERG_VERSION = "1.12.0"
ICEBERG_PACKAGES = [
    f"org.apache.iceberg:iceberg-spark-runtime-{SPARK_MINOR}_2.13:{ICEBERG_VERSION}",
    f"org.apache.iceberg:iceberg-azure-bundle:{ICEBERG_VERSION}",
]
ONELAKE_ICEBERG_URL = "https://onelake.table.fabric.microsoft.com/iceberg"


def _use_azure_cli_credential():
    """
    Make the Azure SDK in Spark's JVM sign in with the Azure CLI login (az login) when ADLSFileIO falls back
    to DefaultAzureCredential. Without this, a machine running the Azure Arc agent (IDENTITY_ENDPOINT set)
    tries the Arc managed identity first, which fails for non-admin users and stops the credential chain.
    The JVM reads the variable when it starts, so it must be set before the first Spark session.
    An AZURE_TOKEN_CREDENTIALS value already set in the environment is kept.
    """
    if "AZURE_TOKEN_CREDENTIALS" in os.environ:
        return
    os.environ["AZURE_TOKEN_CREDENTIALS"] = "AzureCliCredential"
    if SparkContext._active_spark_context is not None:
        logger.warning("AZURE_TOKEN_CREDENTIALS was set after Spark started; restart the kernel for it to take effect")


def _build_session(app_name, packages, conf):
    builder = SparkSession.builder.appName(app_name).master("local[*]").config("spark.jars.packages", ",".join(packages))
    for key, value in conf.items():
        builder = builder.config(key, value)
    return builder.getOrCreate()


def _log_catalog_conf(spark, catalog, keys):
    # Log the values the session actually has (getOrCreate may return an existing session). Never log the token.
    conf = spark.conf
    logger.info(f"spark.sql.catalog.{catalog} = {conf.get(f'spark.sql.catalog.{catalog}', None)}")
    for key in keys:
        name = f"spark.sql.catalog.{catalog}.{key}"
        logger.info(f"{name} = {conf.get(name, None)}")


def _log_session_conf(spark):
    logger.info(f"spark.sql.defaultCatalog = {spark.conf.get('spark.sql.defaultCatalog', None)}")
    logger.info(f"spark.jars.packages = {spark.conf.get('spark.jars.packages', None)}")


def get_spark_session(catalog_url, catalog, token, cloud=None):
    """
    Create a Spark session with Unity Catalog configuration.

    :param catalog_url: The URL of the Unity Catalog.
    :param catalog: The name of the catalog.
    :param token: The authentication token for Unity Catalog.
    :param cloud: Where the table data is stored: "azure", "aws", or None for local storage (OSS Unity Catalog).
    :return: A configured Spark session.
    """

    if cloud and cloud not in CLOUD_PACKAGES:
        raise ValueError(f"cloud must be one of {list(CLOUD_PACKAGES)} or None, got {cloud!r}")

    packages = BASE_PACKAGES + CLOUD_PACKAGES.get(cloud, [])
    conf = {
        "spark.sql.extensions": "io.delta.sql.DeltaSparkSessionExtension",
        "spark.sql.catalog.spark_catalog": "org.apache.spark.sql.delta.catalog.DeltaCatalog",
        f"spark.sql.catalog.{catalog}": "io.unitycatalog.spark.UCSingleCatalog",
        f"spark.sql.catalog.{catalog}.uri": catalog_url,
        f"spark.sql.catalog.{catalog}.token": token,
        "spark.sql.defaultCatalog": catalog,
    }
    spark = _build_session("local-unity-catalog-test", packages, conf)

    _log_catalog_conf(spark, catalog, ["uri"])
    _log_session_conf(spark)
    return spark


def get_onelake_spark_session(warehouse, token, catalog="onelake", catalog_url=ONELAKE_ICEBERG_URL):
    """
    Create a Spark session that reads Fabric OneLake tables through the OneLake Iceberg REST catalog.

    :param warehouse: The Fabric item to use as the catalog: "<workspace>/<item>", e.g. "MyWorkspace/MyLakehouse.Lakehouse".
        Names only work without special characters; otherwise use "<workspace-id>/<item-id>".
    :param token: Microsoft Entra token for the https://storage.azure.com/ audience.
    :param catalog: The Spark catalog name to register the OneLake item under.
    :param catalog_url: The OneLake Iceberg REST endpoint.
    :return: A configured Spark session.
    """
    _use_azure_cli_credential()
    prefix = f"spark.sql.catalog.{catalog}"
    conf = {
        "spark.sql.extensions": "org.apache.iceberg.spark.extensions.IcebergSparkSessionExtensions",
        prefix: "org.apache.iceberg.spark.SparkCatalog",
        f"{prefix}.type": "rest",
        f"{prefix}.uri": catalog_url,
        f"{prefix}.warehouse": warehouse,
        f"{prefix}.token": token,
        # No X-Iceberg-Access-Delegation: vended-credentials header: OneLake answers a table load that asks for
        # vended credentials with 400 Malformed request (seen with OneLake security roles). ADLSFileIO reads the
        # table files with the Azure CLI login instead (see _use_azure_cli_credential), so OneLake checks that user.
        f"{prefix}.io-impl": "org.apache.iceberg.azure.adlsv2.ADLSFileIO",
        "spark.sql.defaultCatalog": catalog,
    }
    spark = _build_session("local-onelake-iceberg-test", ICEBERG_PACKAGES, conf)

    _log_catalog_conf(spark, catalog, ["uri", "warehouse", "io-impl"])
    _log_session_conf(spark)
    return spark


# Test the Spark session creation by running this file directly: python spark_config.py
# Set the catalog_url, catalog, and cloud values in _env.py first, plus either a token
# or a Databricks CLI profile to get an OAuth token from.
if __name__ == "__main__":
    from config import *  # sets up logging and loads _env.py
    from databricks_cli import get_databricks_token

    catalog = databricks_unity_catalog
    catalog_url = databricks_unity_catalog_url
    if databricks_unity_catalog_token:
        token = databricks_unity_catalog_token
    else:
        token = get_databricks_token(databricks_cli_profile)

    spark = get_spark_session(catalog_url, catalog, token, cloud=databricks_cloud)