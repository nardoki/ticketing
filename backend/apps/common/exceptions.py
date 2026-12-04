from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.views import exception_handler


class ConflictError(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "The request conflicts with the current state of the resource."
    default_code = "conflict"


STATUS_CODE_MAP = {
    400: "validation_error",
    401: "unauthenticated",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
}


def _extract_message_and_details(data):
    if isinstance(data, dict):
        if "detail" in data and len(data) == 1:
            return str(data["detail"]), {}
        first_msg = "Validation failed."
        for key, val in data.items():
            if isinstance(val, list) and val:
                first_msg = f"{key}: {val[0]}" if key != "non_field_errors" else str(val[0])
                break
            elif isinstance(val, str):
                first_msg = f"{key}: {val}" if key != "detail" else val
                break
        return first_msg, data
    if isinstance(data, list):
        first_msg = str(data[0]) if data else "Request failed."
        return first_msg, {"non_field_errors": data}
    return str(data), {}


def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        return None

    code = STATUS_CODE_MAP.get(response.status_code, "error")
    if hasattr(exc, "get_codes"):
        raw_code = exc.get_codes()
        if isinstance(raw_code, str) and raw_code not in ("error", "invalid"):
            code = raw_code

    message, details = _extract_message_and_details(response.data)
    response.data = {
        "error": {
            "code": code,
            "message": message,
            "details": details,
        }
    }
    return response
