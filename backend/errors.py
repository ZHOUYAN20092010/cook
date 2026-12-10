"""业务异常。service 层抛 ApiError，最外层中间件统一翻译成 JSON。"""


class ApiError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message
