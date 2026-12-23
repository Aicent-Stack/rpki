# -*- coding: utf-8 -*-
"""roa.rpki.com production service (German ingress).
- Static pages index.html / verify.html / style.css
- POST /api/seal   -> HTTP over reverse tunnel 127.0.0.1:18763 to 03 signer (scope=rpki/*)
- POST /api/verify -> local offline verification (root public key + credential)
Zero private keys on German host; signing happens only on 03.
"""
import os, json, sys, hashlib, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ed25519 as E

CRED = json.load(open(os.path.join(HERE, 'credential.json'), encoding='utf-8'))
ROOT_PUB = bytes.fromhex(open(os.path.join(HERE, 'root_pub.hex'), encoding='utf-8').read().strip())
SIGNER_URL = 'http://127.0.0.1:18763/seal'

def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode('utf-8')

def verify_offline(receipt):
    cs = dict(CRED); csig = bytes.fromhex(cs.pop('sig'))
    if not E.verify(ROOT_PUB, canonical(cs), csig):
        return False, 'credential_root_sig_bad'
    seq_alloc = cs.get('seq_alloc')
    seal_seq = receipt.get('seal_seq')
    if seal_seq is not None:
        if not isinstance(seq_alloc, list) or len(seq_alloc) != 2:
            return False, 'seq_alloc_missing'
        if not isinstance(seal_seq, int) or not (seq_alloc[0] <= seal_seq <= seq_alloc[1]):
            return False, 'seq_out_of_alloc'
    if cs.get('scope') != 'rpki/*':
        return False, 'scope_drift'
    scoped_pub = bytes.fromhex(cs['scoped_pub'])
    fp = E.fingerprint(scoped_pub); fp = fp.hex() if isinstance(fp, bytes) else fp
    if fp[:16] != receipt.get('scoped_fp'):
        return False, 'scoped_fp_mismatch'
    rs = dict(receipt); rsig = bytes.fromhex(rs.pop('sig')); addr = rs.pop('address', '')
    if not E.verify(scoped_pub, canonical(rs), rsig):
        return False, 'record_sig_bad'
    if addr != 'iqa://' + hashlib.sha256(canonical(rs)).hexdigest()[:32] + '.forge.iqa':
        return False, 'address_derive_bad'
    return True, 'VERIFIED'

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, code, obj, ctype='application/json; charset=utf-8'):
        b = obj if isinstance(obj, bytes) else json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(b)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        p = self.path.split('?', 1)[0]
        mapping = {'/': 'index.html', '/index.html': 'index.html', '/verify': 'verify.html',
                   '/verify.html': 'verify.html', '/style.css': 'style.css',
                   '/favicon.svg': 'favicon.svg', '/ed25519.py': 'ed25519.py'}
        if p in mapping:
            fp = os.path.join(HERE, mapping[p])
            if os.path.isfile(fp):
                ct = {'/style.css': 'text/css; charset=utf-8', '/favicon.svg': 'image/svg+xml',
                      '/ed25519.py': 'text/plain; charset=utf-8'}.get(p, 'text/html; charset=utf-8')
                return self._send(200, open(fp, 'rb').read(), ct)
        self._send(404, {'error': 'not found'})

    def do_POST(self):
        p = self.path.split('?', 1)[0]
        try:
            n = int(self.headers.get('Content-Length', 0))
            obj = json.loads(self.rfile.read(n).decode('utf-8'))
        except Exception as e:
            return self._send(400, {'error': 'bad json', 'detail': str(e)[:100]})
        if p == '/api/seal':
            subject = obj.get('subject', '')
            prefix = str(obj.get('prefix', ''))
            if not subject.startswith('rpki/') or not prefix:
                return self._send(403, {'error': 'scope_refused_or_bad_prefix'})
            try:
                req = urllib.request.Request(SIGNER_URL,
                    data=json.dumps(obj, ensure_ascii=False).encode('utf-8'),
                    headers={'Content-Type': 'application/json'})
                with urllib.request.urlopen(req, timeout=20) as resp:
                    out = json.loads(resp.read().decode('utf-8'))
            except Exception as e:
                return self._send(502, {'error': 'signer_unreachable', 'detail': str(e)[:120]})
            return self._send(200, out)
        if p == '/api/verify':
            receipt = obj.get('receipt', obj)
            ok, why = verify_offline(receipt)
            return self._send(200, {'ok': ok, 'why': why, 'organ_stamp': 'IQA Organ Stamp (delegated)', 'seal_seq': receipt.get('seal_seq'), 'seq_alloc': CRED.get('seq_alloc'),
                                    'scope': CRED.get('scope'), 'serial': CRED.get('serial'),
                                    'prefix': receipt.get('prefix'), 'asn': receipt.get('asn')})
        self._send(404, {'error': 'not found'})

if __name__ == '__main__':
    print('[roa-prod] http://127.0.0.1:8132/', flush=True)
    ThreadingHTTPServer(('127.0.0.1', 8132), H).serve_forever()
