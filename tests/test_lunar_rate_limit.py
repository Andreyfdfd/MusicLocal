import unittest
import io
from urllib.error import HTTPError
from musiclocal.update_core import API, ReleaseCache, ReleaseResult, check_release

class RateLimitTests(unittest.TestCase):
    def test_limit_body(self):
        def fail(*a, **k):
            raise HTTPError(API,403,'limit',{},io.BytesIO(b'API rate limit exceeded'))
        self.assertEqual(check_release(opener=fail).status,'rate_limited')
    def test_reset_header(self):
        import time
        reset=int(time.time())+500
        def fail(*a, **k):
            raise HTTPError(API,403,'limit',{'X-RateLimit-Remaining':'0','X-RateLimit-Reset':str(reset)},None)
        self.assertEqual(check_release(opener=fail).retry_at,reset)
    def test_cache(self):
        now=[100]; calls=[]
        def fetch():
            calls.append(1); return ReleaseResult('current')
        cache=ReleaseCache(fetch,lambda:now[0])
        cache.check(); cache.check(); self.assertEqual(len(calls),1)
        now[0]+=3600; cache.check(); self.assertEqual(len(calls),2)
    def test_backoff(self):
        now=[100]; calls=[]
        def fetch():
            calls.append(1); return ReleaseResult('rate_limited',retry_at=200)
        cache=ReleaseCache(fetch,lambda:now[0])
        cache.check(); now[0]=199; cache.check(); self.assertEqual(len(calls),1)
        now[0]=200; cache.check(); self.assertEqual(len(calls),2)
