def test_unauthorized(client):
    assert client.post('/orders/create',json={'item_id':1,'quantity':1}).status_code==401
def test_wrong_role(client,auth):
    assert client.get('/kitchen/orders',headers=auth(1)).status_code==403
def test_foreign_order(client,auth):
    oid=client.post('/orders/create',json={'item_id':1,'quantity':1},headers=auth(1)).json()['order_id']
    assert client.post(f'/orders/{oid}/cancel',headers=auth(2)).status_code==403
def test_rate_limit(client):
    for _ in range(5):
        assert client.post('/auth/login',data={'username':'u1@example.com','password':'wrong'}).status_code==401
    assert client.post('/auth/login',data={'username':'u1@example.com','password':'wrong'}).status_code==429
def test_payload_cannot_impersonate(client,auth):
    assert client.post('/orders/create',json={'item_id':1,'quantity':1,'user_id':2},headers=auth(1)).status_code==422
def test_login_and_registration(client):
    r=client.post('/users/register',json={'name':'New','email':'new@example.com','password':'password123'})
    assert r.status_code==201 and r.json()['role']=='student' and 'password_hash' not in r.json()
    assert client.post('/auth/login',data={'username':'new@example.com','password':'password123'}).status_code==200
def test_menu_protected(client,auth):
    assert client.post('/menu/items',json={'name':'Soup','price':'30'},headers=auth(1)).status_code==403
    assert client.post('/menu/items',json={'name':'Soup','price':'30'},headers=auth(3)).status_code==201
def test_foreign_delivery_before_rpc(client,auth):
    oid=client.post('/orders/create',json={'item_id':1,'quantity':1},headers=auth(1)).json()['order_id']
    assert client.get(f'/delivery/{oid}',headers=auth(2)).status_code==403
