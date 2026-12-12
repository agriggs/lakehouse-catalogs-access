import json
import logging
import shutil
import subprocess

logger = logging.getLogger(__name__)

# OneLake (filesystem and table APIs) accepts tokens for the Azure Storage audience.
STORAGE_RESOURCE = "https://storage.azure.com/"


def _az():
    # On Windows the Azure CLI is az.cmd, which subprocess only finds through its full path.
    path = shutil.which("az")
    if not path:
        raise FileNotFoundError("Azure CLI (az) not found on PATH. Install it and run: az login")
    return path


def get_azure_storage_token(tenant=None):
    """
    Get a Microsoft Entra access token for OneLake from the Azure CLI login (az login).
    The token lasts about an hour; call again for a fresh one.

    :param tenant: Optional tenant ID or domain, for accounts in more than one tenant.
    :return: The access token.
    """
    command = [_az(), "account", "get-access-token", "--resource", STORAGE_RESOURCE, "--output", "json"]
    if tenant:
        command += ["--tenant", tenant]

    logger.info(f"Get Azure Storage token using Azure CLI{f' for tenant: {tenant}' if tenant else ''}")
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise Exception(f"Failed to retrieve Azure token (run 'az login' first): {result.stderr.strip()}")

    token_data = json.loads(result.stdout)
    if "accessToken" not in token_data:
        raise ValueError("Access token not found in Azure CLI response")

    user = _get_signed_in_user()
    logger.info(f"Azure token retrieved successfully for user: {user or 'unknown'}, expires: {token_data.get('expiresOn')}")
    print(f"Logged in as: {user or 'unknown'}")

    return token_data["accessToken"]


def _get_signed_in_user():
    try:
        result = subprocess.run(
            [_az(), "account", "show", "--query", "user.name", "--output", "tsv"],
            capture_output=True,
            text=True
        )
        if result.returncode == 0:
            return result.stdout.strip() or None
    except Exception:
        pass
    return None
