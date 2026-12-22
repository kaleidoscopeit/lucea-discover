"""Stable application errors for API consumers."""


class AppError(ValueError):
    def __init__(self, code, params=None):
        self.code = code
        self.params = params or {}
        super().__init__(code)


def error_response(error):
    if isinstance(error, AppError):
        return {"error_code": error.code, "error_params": error.params}
    return {"error_code": "OPERATION_FAILED", "error_params": {}}
