from typing import Protocol
from app.core.errors import Forbidden, NotFound, Conflict
class DeliveryPort(Protocol):
    def get(self, oid): ...
    def assign(self, oid, cid): ...
    def complete(self, did): ...
class DeliveryService:
    def __init__(self, client: DeliveryPort, orders): self.client, self.orders = client, orders
    def get(self, oid, actor):
        order = self.orders.order(oid)
        if not order: raise NotFound("Order not found")
        if actor.role not in ("admin", "courier") and order.user_id != actor.id:
            raise Forbidden("Another user's delivery")
        data = self.client.get(oid)
        if actor.role == "courier" and data["courier_id"] != actor.id:
            raise Forbidden("Another courier's delivery")
        return data
    def assign(self, oid, cid, actor):
        if actor.role != "admin": raise Forbidden("Admin required")
        order, courier = self.orders.order(oid), self.orders.user(cid)
        if not order or not courier: raise NotFound("Order or courier not found")
        if courier.role != "courier": raise Conflict("User is not a courier")
        if order.status != "paid": raise Conflict("Order must be paid")
        return self.client.assign(oid, cid)
    def complete(self, oid, actor):
        if actor.role not in ("courier", "admin"): raise Forbidden("Courier required")
        data = self.get(oid, actor)
        return self.client.complete(data["id"])
