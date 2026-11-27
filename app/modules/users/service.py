from typing import Protocol
from app.core.errors import Conflict
class UsersPort(Protocol):
    def by_email(self, email): ...
    def create(self, name, email, hashed): ...
class UserService:
    def __init__(self, repository: UsersPort, hasher):
        self.repository, self.hasher = repository, hasher
    def register(self, name, email, password):
        email = email.lower()
        if self.repository.by_email(email):
            raise Conflict("Email already registered")
        return self.repository.create(name, email, self.hasher(password))
