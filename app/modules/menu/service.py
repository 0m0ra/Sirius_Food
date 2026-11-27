from typing import Protocol
from decimal import Decimal
from app.core.errors import DomainError
class MenuPort(Protocol):
    def get_all(self, category=None): ...
    def get(self, item_id): ...
    def save(self, data, item_id=None): ...
class MenuService:
    def __init__(self, repository: MenuPort): self.repository = repository
    def all(self, category=None): return self.repository.get_all(category)
    def get(self, item_id): return self.repository.get(item_id)
    def save(self, data, item_id=None):
        if Decimal(data["price"]) <= 0: raise DomainError("Price must be positive")
        return self.repository.save(data, item_id)
