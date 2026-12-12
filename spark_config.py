import logging
from importlib.metadata import version

import pyspark
from pyspark.sql import SparkSession

logger = logging.getLogger(__name__)

# Versions of pyspark and delta-spark come from pyproject.toml, so the jars below always match them.
# Maven jars that have no Python package are pinned here.
SPARK_MINOR = ".".join(pyspark.__version__.split(".")[:2])  # e.g. "4.1"
DELTA_VERSION = version("delta-spark")
UNITY_CATALOG_SPARK_VERSION = "0.8.0"
HADOOP_VERSION = "3.4.2"  # must match the hadoop-client-*.jar bundled in pyspark/jars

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


def get_spark_session(catalog_url, catalog, token, cloud=None):
    """
    Create a Spark session with Unity Catalog configuration.

    :param catalog_url: The URL of the Unity Catalog.
    :param catalog: The name of the catalog.
    :param token: The authentication token for Unity Catalog.
    :param cloud: Where the table data is stored: "azure", "aws", or None for local storage (OSS Unity Catalog).
    :return: A configured Spark session.
    """

    if cloud != "" and cloud not in CLOUD_PACKAGES:
        raise ValueError(f"cloud must be one of {list(CLOUD_PACKAGES)} or None, got {cloud!r}")

    packages = ",".join(BASE_PACKAGES + CLOUD_PACKAGES.get(cloud, []))

    # Create a Spark session with Unity Catalog configuration
    spark = SparkSession.builder \
        .appName("local-unity-catalog-test") \
        .master("local[*]") \
        .config("spark.jars.packages", packages) \
        .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension") \
        .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog") \
        .config(f"spark.sql.catalog.{catalog}", "io.unitycatalog.spark.UCSingleCatalog") \
        .config(f"spark.sql.catalog.{catalog}.uri", catalog_url) \
        .config(f"spark.sql.catalog.{catalog}.token", token) \
        .config("spark.sql.defaultCatalog", catalog) \
        .getOrCreate()

    # Log the values the session actually has (getOrCreate may return an existing session). Never log the token.
    conf = spark.conf
    logger.info(f"spark.sql.catalog.{catalog} = {conf.get(f'spark.sql.catalog.{catalog}', None)}")
    logger.info(f"spark.sql.catalog.{catalog}.uri = {conf.get(f'spark.sql.catalog.{catalog}.uri', None)}")
    logger.info(f"spark.sql.defaultCatalog = {conf.get('spark.sql.defaultCatalog', None)}")
    logger.info(f"spark.jars.packages = {conf.get('spark.jars.packages', None)}")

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