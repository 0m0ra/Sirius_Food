import os
import time
import hmac
from concurrent import futures
import grpc
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
import delivery_pb2 as pb
import delivery_pb2_grpc as rpc
from delivery.store import Delivery, Session, initialize
SECRET = os.environ["SERVICE_TOKEN"]
class Server(rpc.DeliveryServiceServicer):
    def authorize(self, context):
        supplied = dict(context.invocation_metadata()).get("x-service-token", "")
        if not hmac.compare_digest(supplied, SECRET): context.abort(grpc.StatusCode.UNAUTHENTICATED, "Invalid service token")
    def AssignCourier(self, request, context):
        self.authorize(context)
        if request.order_id <= 0 or request.courier_id <= 0: context.abort(grpc.StatusCode.INVALID_ARGUMENT, "Positive IDs required")
        try:
            with Session.begin() as db:
                row = db.scalar(select(Delivery).where(Delivery.order_id == request.order_id).with_for_update())
                if not row:
                    row = Delivery(order_id=request.order_id); db.add(row)
                if row.courier_id and row.courier_id != request.courier_id:
                    context.abort(grpc.StatusCode.ALREADY_EXISTS, "Courier already assigned")
                if row.status != "delivered": row.status = "in_progress"
                row.courier_id = request.courier_id
                db.flush()
                response = pb.AssignCourierResponse(delivery_id=row.id, status=row.status)
            return response
        except IntegrityError:
            context.abort(grpc.StatusCode.ABORTED, "Concurrent assignment; retry")
    def GetDelivery(self, request, context):
        self.authorize(context)
        with Session() as db:
            row = db.scalar(select(Delivery).where(Delivery.order_id == request.order_id))
            if not row: context.abort(grpc.StatusCode.NOT_FOUND, "Delivery not found")
            return pb.GetDeliveryResponse(id=row.id, status=row.status, courier_id=row.courier_id or 0)
    def CompleteDelivery(self, request, context):
        self.authorize(context)
        with Session.begin() as db:
            row = db.scalar(select(Delivery).where(Delivery.id == request.delivery_id).with_for_update())
            if not row: context.abort(grpc.StatusCode.NOT_FOUND, "Delivery not found")
            if not row.courier_id: context.abort(grpc.StatusCode.FAILED_PRECONDITION, "Assign a courier first")
            row.status = "delivered"
        return pb.CompleteDeliveryResponse(status="delivered")
    def TrackDelivery(self, request, context):
        self.authorize(context)
        # Educational simulation requested in work 6, not actual GPS tracking.
        self.GetDelivery(pb.GetDeliveryRequest(order_id=request.order_id), context)
        for status in ["in_progress", "on_the_way", "delivered"]:
            if not context.is_active(): return
            yield pb.DeliveryStatus(status=status)
            time.sleep(2)
def main():
    initialize()
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    rpc.add_DeliveryServiceServicer_to_server(Server(), server)
    server.add_insecure_port("[::]:50051")
    server.start(); print("Delivery gRPC listening on 50051", flush=True)
    server.wait_for_termination()
if __name__ == "__main__": main()
