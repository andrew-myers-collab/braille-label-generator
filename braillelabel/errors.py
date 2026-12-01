"""One error type for every input rule. The code is the BRLnnn id."""


class BrlError(Exception):
    def __init__(self, code, message):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message
