"""Run inside the api container: python -m scripts.benchmark --token TOKEN."""
import argparse
import json
import statistics
import time
import httpx
from app.tasks.receipts import write_receipt
p=argparse.ArgumentParser();p.add_argument('--token',required=True);p.add_argument('--base',default='http://localhost:8000');p.add_argument('--runs',type=int,default=3);a=p.parse_args()
result={}
with httpx.Client(base_url=a.base,headers={'Authorization':'Bearer '+a.token},timeout=120) as client:
    for mode in ['background','synchronous']:
        times=[]
        for _ in range(a.runs):
            start=time.perf_counter()
            r=client.post('/orders/create',json={'item_id':1,'quantity':1});r.raise_for_status()
            if mode=='synchronous':write_receipt(r.json()['order_id'])
            times.append(round((time.perf_counter()-start)*1000,2))
        result[mode]={'milliseconds':times,'median_ms':statistics.median(times)}
print(json.dumps(result,indent=2))
