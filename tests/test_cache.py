from decimal import Decimal
from app.modules.menu.repository import MenuRepository
from app.models import MenuItem
def test_cache_hit_and_invalidation(db,cache,monkeypatch):
    r=MenuRepository(db,cache);data=r.get_all();assert data[0]['name']=='Сырники'
    assert 290<=cache.ttl('menu:all')<=300
    original=r._query
    monkeypatch.setattr(r,'_query',lambda *_: (_ for _ in ()).throw(AssertionError('DB queried on cache hit')))
    assert r.get_all()==data
    monkeypatch.setattr(r,'_query',original)
    r.get_all(1);assert 590<=cache.ttl('menu:category:1')<=600
    r.save({'name':'New','price':Decimal('170'),'category_id':2,'is_available':True},1)
    assert cache.get('menu:all') is None and cache.get('menu:category:1') is None
    assert r.get_all()[0]['name']=='New'
def test_redis_failure_read_fallback(db):
    from redis.exceptions import ConnectionError
    class Broken:
        def get(self,key):raise ConnectionError()
    assert MenuRepository(db,Broken()).get_all()[0]['id']==1
def test_stampede_single_loader(cache):
    import time
    from concurrent.futures import ThreadPoolExecutor
    r=MenuRepository(None,cache)
    calls=[]
    def load(category=None):
        calls.append(1);time.sleep(.1);return [{'id':1}]
    r._query=load
    with ThreadPoolExecutor(max_workers=8) as pool:
        results=list(pool.map(lambda _:r.get_all(),range(8)))
    assert len(calls)==1 and all(x==[{'id':1}] for x in results)
