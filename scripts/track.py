import os, sys
import grpc
import delivery_pb2 as pb
import delivery_pb2_grpc as rpc
with grpc.insecure_channel(os.getenv("DELIVERY_ADDRESS", "localhost:50051")) as channel:
    stream = rpc.DeliveryServiceStub(channel).TrackDelivery(
        pb.TrackDeliveryRequest(order_id=int(sys.argv[1])), timeout=15,
        metadata=(("x-service-token", os.environ["SERVICE_TOKEN"]),))
    for status in stream: print(status.status)
