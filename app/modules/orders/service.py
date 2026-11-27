from typing import Protocol
from app.core.errors import DomainError, NotFound, Forbidden, Conflict
class OrdersPort(Protocol):
    def transaction(self): ...
    def user(self, uid): ...
    def item(self, iid): ...
    def order(self, oid): ...
    def create(self, **data): ...
    def emit(self, topic, data): ...
class OrderService:
    def __init__(self, repository: OrdersPort): self.repository = repository
    def create_order(self, user_id, item_id, quantity):
        if quantity <= 0: raise DomainError("Quantity must be positive")
        r = self.repository
        with r.transaction():
            user, item = r.user(user_id), r.item(item_id)
            if not user or not item: raise NotFound("User or dish not found")
            if not item.is_available: raise DomainError("Dish unavailable")
            total = item.price * quantity
            if user.balance < total: raise DomainError("Insufficient balance")
            user.balance -= total
            order = r.create(user_id=user.id, item_id=item.id, quantity=quantity, total=total, status="processing")
            r.emit("order.created", {"order_id": order.id, "user_id": user.id, "total": str(total)})
            return order.id
    def owned(self, order, actor):
        if order is None: raise NotFound("Order not found")
        if order.user_id != actor.id and actor.role != "admin": raise Forbidden("Another user's order")
    def pay(self, order_id, actor):
        r = self.repository
        with r.transaction():
            order = r.order(order_id); self.owned(order, actor)
            if order.status == "paid": return
            if order.status != "processing": raise Conflict("Order cannot be paid")
            # Funds were reserved/debited at create. Do not debit them a second time.
            order.status = "paid"
            r.emit("order.paid", {"order_id": order.id, "user_id": order.user_id, "total": str(order.total)})
    def cancel(self, order_id, actor):
        r = self.repository
        with r.transaction():
            order = r.order(order_id); self.owned(order, actor)
            if order.status == "cancelled": return
            if order.status != "processing": raise Conflict("Only unconfirmed orders can be cancelled")
            r.user(order.user_id).balance += order.total
            order.status = "cancelled"
            r.emit("order.cancelled", {"order_id": order.id})
