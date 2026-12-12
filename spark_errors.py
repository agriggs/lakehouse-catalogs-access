"""
Run Spark SQL and table reads, printing catalog REST errors (Unity Catalog, Iceberg REST) as one readable line
instead of a long Java stack trace. Errors that don't carry a REST error payload are re-raised.
"""
import ast
import json
import re

from py4j.protocol import Py4JJavaError


def _parse_error_payload(text):
    match = re.search(r'\{.*\}', text, re.DOTALL)
    if not match:
        return None
    raw = match.group()
    # Payload may be JSON or a Python dict repr (single quotes)
    for parse in (json.loads, ast.literal_eval):
        try:
            return parse(raw)
        except (ValueError, SyntaxError):
            pass
    return None


# Iceberg's REST client turns HTTP errors into these exceptions, with a plain-text message and no JSON payload
ICEBERG_HTTP_STATUS = {
    "BadRequestException": 400,
    "NotAuthorizedException": 401,
    "ForbiddenException": 403,
    "NoSuchNamespaceException": 404,
    "NoSuchTableException": 404,
    "NoSuchViewException": 404,
    "AlreadyExistsException": 409,
    "CommitFailedException": 409,
    "ServiceFailureException": 500,
    "ServiceUnavailableException": 503,
}


def _print_error(error_type, http_status, message, error_code=None):
    code = f", ErrorCode {error_code}" if error_code else ""
    print(f"{error_type} (HTTP {http_status}{code}): {message}")


def _handle_rest_payload(java_exception):
    # Unity Catalog (Databricks): the message carries the REST error, e.g. {'error': {'message', 'type', 'code'}}
    payload = _parse_error_payload(str(java_exception.getMessage()))
    if not isinstance(payload, dict):
        return False
    error = payload.get('error', payload)   # nested {'error': {...}} or flat
    if not isinstance(error, dict):
        return False
    message = str(error.get('message', ''))
    error_type = error.get('type') or error.get('error_code')
    code_match = re.search(r'\[ErrorCode:\s*(\d+)\]', message)
    clean_message = re.sub(r'\s*\[ErrorCode:.*$', '', message)   # drop the code and request_id
    _print_error(error_type, error.get('code'), clean_message, code_match.group(1) if code_match else None)
    return True


def _handle_iceberg_exception(java_exception):
    # Iceberg REST catalog (Fabric OneLake): find an org.apache.iceberg.exceptions.* in the cause chain
    current, depth = java_exception, 0
    while current is not None and depth < 10:
        class_name = str(current.getClass().getName())
        if class_name.startswith("org.apache.iceberg.exceptions."):
            error_type = class_name.rsplit(".", 1)[-1]
            _print_error(error_type, ICEBERG_HTTP_STATUS.get(error_type, "?"), str(current.getMessage()))
            return True
        current, depth = current.getCause(), depth + 1
    return False


def _handle_py4j_error(e):
    if _handle_rest_payload(e.java_exception) or _handle_iceberg_exception(e.java_exception):
        return None
    raise e


def sql(spark, query):
    try:
        return spark.sql(query)
    except Py4JJavaError as e:
        return _handle_py4j_error(e)


def read_table(spark, table_name):
    try:
        return spark.read.table(table_name)
    except Py4JJavaError as e:
        return _handle_py4j_error(e)
