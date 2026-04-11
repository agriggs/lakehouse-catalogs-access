import subprocess
import json
import logging

logger = logging.getLogger(__name__)

def _get_current_user(databricks_profile):
    try:
        result = subprocess.run(
            ['databricks', 'current-user', 'me', '--profile', databricks_profile, '--output', 'JSON'],
            capture_output=True,
            text=True
        )
        if result.returncode == 0:
            user_data = json.loads(result.stdout)
            return user_data.get('userName')
    except Exception:
        pass
    return None


def get_databricks_token(databricks_profile):
    logger.info(f"Get Databricks OAuth token using CLI for profile: {databricks_profile}")
    try:
        result = subprocess.run(
            ['databricks', 'auth', 'token', '--profile', databricks_profile, '--output', 'JSON'],
            capture_output=True,
            text=True
        )
        if result.returncode != 0:
            raise Exception(f"Error retrieving Databricks OAuth token: {result.stderr}")

        token_data = json.loads(result.stdout)
        if 'access_token' not in token_data:
            raise ValueError("Access token not found in response")

        current_user = _get_current_user(databricks_profile)
        logger.info(f"Databricks OAuth token retrieved successfully for user: {current_user or 'unknown'}")
        print(f"Logged in as: {current_user or 'unknown'}")

        return token_data['access_token']
    except Exception as e:
        raise Exception(f"Failed to retrieve Databricks OAuth token: {str(e)}")
