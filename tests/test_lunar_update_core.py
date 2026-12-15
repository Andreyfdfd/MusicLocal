import io
import json
import unittest
from urllib.error import HTTPError, URLError
from musiclocal.update_core import API, REPOSITORY, check_release, interpret_release, version_tuple

class Response(io.BytesIO):
    def geturl(self): return API

class UpdateTests(unittest.TestCase):
    def release(self, tag='v2.10.0', **kw):
        return dict(tag_name=tag, draft=False, prerelease=False, assets=[], **kw)
    def test_numeric(self):
        self.assertGreater(version_tuple('2.10.0'),version_tuple('2.9.0'))
    def test_current(self):
        self.assertEqual(interpret_release(self.release('v2.1.0')).status,'current')
    def test_older(self):
        self.assertEqual(interpret_release(self.release('v1.9.0')).status,'current')
    def test_new(self):
        self.assertEqual(interpret_release(self.release()).status,'available')
    def test_prerelease(self):
        data=self.release(); data['prerelease']=True
        self.assertEqual(interpret_release(data).status,'no_release')
    def test_draft(self):
        data=self.release(); data['draft']=True
        self.assertEqual(interpret_release(data).status,'no_release')
    def test_invalid_tag(self):
        self.assertEqual(interpret_release(self.release('v2.1.0-beta')).status,'unavailable')
    def test_asset(self):
        data=self.release(); name='MusicLocal-2.10.0-Setup.exe'
        data['assets']=[dict(name=name,state='uploaded',browser_download_url=f'https://github.com/{REPOSITORY}/releases/download/v2.10.0/{name}',digest='sha256:'+'a'*64)]
        result=interpret_release(data)
        self.assertTrue(result.installer_url); self.assertEqual(result.sha256,'a'*64)
        data['assets'][0]['browser_download_url']='https://example.com/a.exe'
        self.assertFalse(interpret_release(data).installer_url)
    def test_no_digest(self):
        data=self.release(); name='MusicLocal-2.10.0-Setup.exe'
        data['assets']=[dict(name=name,state='uploaded',browser_download_url=f'https://github.com/{REPOSITORY}/releases/download/v2.10.0/{name}')]
        self.assertEqual(interpret_release(data).sha256,'')
    def test_http(self):
        self.assertEqual(check_release(opener=lambda *a,**k:Response(json.dumps(self.release()).encode())).status,'available')
    def test_offline(self):
        def fail(*a,**k): raise URLError('offline')
        self.assertEqual(check_release(opener=fail).status,'unavailable')
    def test_http_errors(self):
        for code,status in [(404,'no_release'),(403,'unavailable'),(500,'unavailable')]:
            def fail(*a,**k): raise HTTPError(API,code,'error',{},None)
            self.assertEqual(check_release(opener=fail).status,status)
    def test_invalid_json(self):
        self.assertEqual(check_release(opener=lambda *a,**k:Response(b'bad')).status,'unavailable')
