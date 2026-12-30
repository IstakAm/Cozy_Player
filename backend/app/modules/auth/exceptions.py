



class EmailAlreadyRegisteredError(ValueError):

    def __init__(self):
        super().__init__("Email already registered")