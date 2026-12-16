import hashlib, re, tempfile, time
from pathlib import Path
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.parse import urlsplit
from .update_core import REPOSITORY, CURRENT_VERSION, version_tuple

MAX_BYTES = 1024**3

def trusted(url):
    p=urlsplit(url)
    return p.scheme=='https' and p.netloc in ('github.com','release-assets.githubusercontent.com','objects.githubusercontent.com')

class Redirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not trusted(newurl): raise ValueError('Untrusted redirect')
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def validate(result):
    v=result.version
    if result.status!='available' or version_tuple(v)<=version_tuple(CURRENT_VERSION): raise ValueError('Invalid version')
    name=f'MusicLocal-{v}-Setup.exe'
    if result.installer_url not in [f'https://github.com/{REPOSITORY}/releases/download/{tag}/{name}' for tag in (v,'v'+v)]: raise ValueError('Invalid asset')
    if not re.fullmatch('[a-fA-F0-9]{64}',result.sha256): raise ValueError('Missing SHA-256')
    return name

def verify_installer(path, result):
    name = validate(result)
    path = Path(path)
    if path.name != name or path.is_symlink() or not path.is_file():
        raise ValueError('Invalid installer path')
    digest = hashlib.sha256()
    count = 0
    with path.open('rb') as stream:
        if stream.read(2) != b'MZ':
            raise ValueError('Not an executable')
        stream.seek(0)
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            count += len(chunk)
            if count > MAX_BYTES:
                raise ValueError('Too large')
            digest.update(chunk)
    if digest.hexdigest() != result.sha256.lower():
        raise ValueError('Integrity check failed')


def download(result,cancel,progress,opener=None):
    name=validate(result)
    folder=Path(tempfile.mkdtemp(prefix='MusicLocal-update-'))
    part=folder/(name+'.part'); target=folder/name
    digest=hashlib.sha256(); count=0; start=time.monotonic()
    try:
        request=Request(result.installer_url,headers={'User-Agent':'MusicLocal-Update','Accept-Encoding':'identity'})
        with (opener or build_opener(Redirect()).open)(request,timeout=8) as response, part.open('xb') as out:
            if not trusted(response.geturl()): raise ValueError('Untrusted response')
            total=int(response.headers.get('Content-Length') or 0)
            if total<0 or total>MAX_BYTES: raise ValueError('Invalid size')
            while True:
                if cancel.is_set(): raise InterruptedError()
                if time.monotonic()-start>1800: raise TimeoutError()
                chunk=response.read(65536)
                if not chunk: break
                count+=len(chunk)
                if count>MAX_BYTES: raise ValueError('Too large')
                out.write(chunk); digest.update(chunk); progress(count,total)
        if cancel.is_set(): raise InterruptedError()
        if not count or (total and total!=count) or digest.hexdigest()!=result.sha256.lower(): raise ValueError('Integrity check failed')
        with part.open('rb') as f:
            if f.read(2)!=b'MZ': raise ValueError('Not an executable')
        part.rename(target)
        return target
    except BaseException:
        part.unlink(missing_ok=True); target.unlink(missing_ok=True); folder.rmdir(); raise
