"""Stable reasons a production item needs a change outside its retry loop."""


class ProductionBlocked(RuntimeError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
