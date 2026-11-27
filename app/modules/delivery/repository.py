import grpc
import delivery_pb2 as pb
import delivery_pb2_grpc as rpc
from app.core.config import DELIVERY_ADDRESS, SERVICE_TOKEN
from app.core.errors import NotFound, Conflict, Unavailable, DomainError
class DeliveryGrpcClient:
    def call(self, method, request):
        try:
            with grpc.insecure_channel(DELIVERY_ADDRESS) as channel:
                return getattr(rpc.DeliveryServiceStub(channel), method)(request, timeout=3,
                    metadata=(("x-service-token", SERVICE_TOKEN),))
        except grpc.RpcError as e:
            if e.code() == grpc.StatusCode.NOT_FOUND: raise NotFound("Delivery not found")
            if e.code() in [grpc.StatusCode.ALREADY_EXISTS, grpc.StatusCode.ABORTED]: raise Conflict(e.details())
            if e.code() in [grpc.StatusCode.FAILED_PRECONDITION, grpc.StatusCode.INVALID_ARGUMENT]: raise DomainError(e.details())
            raise Unavailable("Delivery service unavailable")
    def get(self, oid):
        x = self.call("GetDelivery", pb.GetDeliveryRequest(order_id=oid))
        return {"id": x.id, "courier_id": x.courier_id, "status": x.status}
    def assign(self, oid, cid):
        x = self.call("AssignCourier", pb.AssignCourierRequest(order_id=oid, courier_id=cid))
        return {"delivery_id": x.delivery_id, "status": x.status}
    def complete(self, did):
        x = self.call("CompleteDelivery", pb.CompleteDeliveryRequest(delivery_id=did))
        return {"status": x.status}
