import hashlib
from redis.exceptions import RedisError
from fastapi import HTTPException
from app.core.redis import redis
SCRIPT = """
local n = redis.call('INCR', KEYS[1])
if n == 1 then redis.call('EXPIRE', KEYS[1], ARGV[1]) end
return n
"""
def check_login(ip, username):
    # IP and account limits are independent: changing usernames does not bypass IP protection.
    keys = ["login:ip:" + ip, "login:user:" + hashlib.sha256(username.lower().encode()).hexdigest()]
    try:
        counts = [int(redis.eval(SCRIPT, 1, key, 60)) for key in keys]
    except RedisError:
        raise HTTPException(503, "Login limiter unavailable")
    if counts[0] > 30 or counts[1] > 5:
        raise HTTPException(429, "Too many login attempts", headers={"Retry-After": "60"})
