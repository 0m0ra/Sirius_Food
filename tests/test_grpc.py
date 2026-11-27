from concurrent import futures
import grpc
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
import delivery_pb2 as pb
import delivery_pb2_grpc as rpc
from delivery.store import Base
from delivery_server import Server
@pytest.fixture
def stub(monkeypatch):
    import delivery_server
    engine=create_engine('sqlite://',connect_args={'check_same_thread':False},poolclass=StaticPool)
    Base.metadata.create_all(engine);monkeypatch.setattr(delivery_server,'Session',sessionmaker(engine))
    server=grpc.server(futures.ThreadPoolExecutor(max_workers=2))
    rpc.add_DeliveryServiceServicer_to_server(Server(),server)
    port=server.add_insecure_port('127.0.0.1:0');server.start()
    with grpc.insecure_channel(f'127.0.0.1:{port}') as channel:yield rpc.DeliveryServiceStub(channel)
    server.stop(0).wait();engine.dispose()
META=(('x-service-token','test-service-secret'),)
def test_grpc_roundtrip(stub):
    assigned=stub.AssignCourier(pb.AssignCourierRequest(order_id=1,courier_id=4),metadata=META,timeout=3)
    again=stub.AssignCourier(pb.AssignCourierRequest(order_id=1,courier_id=4),metadata=META,timeout=3)
    assert assigned.delivery_id==again.delivery_id
    assert stub.GetDelivery(pb.GetDeliveryRequest(order_id=1),metadata=META,timeout=3).courier_id==4
    assert stub.CompleteDelivery(pb.CompleteDeliveryRequest(delivery_id=assigned.delivery_id),metadata=META,timeout=3).status=='delivered'
def test_grpc_requires_token(stub):
    with pytest.raises(grpc.RpcError) as e:stub.GetDelivery(pb.GetDeliveryRequest(order_id=1),timeout=3)
    assert e.value.code()==grpc.StatusCode.UNAUTHENTICATED
