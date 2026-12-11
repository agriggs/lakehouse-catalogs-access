import sys

from config import *

from spark_config import get_spark_session
from databricks_cli import get_databricks_token

# Configuration
catalog_url = databricks_unity_catalog_url
catalog = databricks_unity_catalog
schema_name = databricks_unity_catalog_schema
table_name = "awards_details"


def main():
    # Use the token from _env.py if set, otherwise get an OAuth token from the Databricks CLI
    if databricks_unity_catalog_token:
        token = databricks_unity_catalog_token
    else:
        token = get_databricks_token(databricks_cli_profile)

    logger.info("Create Spark session")
    spark = get_spark_session(catalog_url, catalog, token, cloud=databricks_cloud)

    try:
        # Read the Delta table from Unity Catalog
        full_name = f"`{catalog}`.`{schema_name}`.`{table_name}`"
        logger.info(f"Reading Delta table: {full_name}")
        df = spark.read.table(full_name)

        # Log schema and row count
        logger.info("Successfully read Delta table. Schema:")
        df.printSchema()
        logger.info(f"Total rows: {df.count()}")

        # Show sample data
        logger.info("Sample data from the Delta table:")
        df.show(5)
    finally:
        spark.stop()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        logger.exception("Failed to read the Unity Catalog table")
        sys.exit(1)
