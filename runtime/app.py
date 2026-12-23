# -*- coding: utf-8 -*-
"""roa.rpki.com production service (German ingress).
- Static pages index.html / verify.html / style.css / credential.json / root_pub.hex
- POST /api/seal   -> HTTP over reverse tunnel 127.0.0.1:18763 to 03 signer (scope=rpki/*)
- POST /api/verify -> local offline verification: v:3 five-step paired, v:1/v:2 four-step legacy
Zero private keys on German host; signing happens only on 03.
"""
import os, json, sys, re, hashlib, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ed25519 as E

CRED = json.load(open(os.path.join(HERE, 'credential.json'), encoding='utf-8'))
LEGACY = {}
_lp = os.path.join(HERE, 'credential_legacy.json')
if os.path.isfile(_lp):
    for _c in json.load(open(_lp, encoding='utf-8')):
        LEGACY[_c['serial']] = _c
ROOT_PUB = bytes.fromhex(open(os.path.join(HERE, 'root_pub.hex'), encoding='utf-8').read().strip())
SIGNER_URL = 'http://127.0.0.1:18763/seal'
HASH_INTENT = re.compile(r'^[0-9a-f]{8}$')

def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode('utf-8')

def _cred_root_ok(cred):
    cs = dict(cred); csig = bytes.fromhex(cs.pop('sig'))
    return E.verify(ROOT_PUB, canonical(cs), csig)

def _route_shard(intent_uri):
    return hashlib.sha256(intent_uri[7:].split('/', 1)[0].encode('ascii')).hexdigest()[:32]

def verify_offline(receipt):
    cred = CRED if receipt.get('cred_serial') == CRED.get('serial') else LEGACY.get(receipt.get('cred_serial'))
    if cred is None:
        return False, 'credential_not_in_directory', {}
    if not _cred_root_ok(cred):
        return False, 'credential_root_sig_bad', {}
    scoped_pub = bytes.fromhex(cred['scoped_pub'])
    fp = E.fingerprint(scoped_pub); fp = fp.hex() if isinstance(fp, bytes) else fp
    seq_alloc = cred.get('seq_alloc')
    seal_seq = receipt.get('seal_seq')
    extras = {'credential_version': cred.get('v', 1), 'verification_path': 'legacy'}

    if cred.get('v') == 3:
        extras['verification_path'] = 'paired'
        iu = receipt.get('intent_uri', '')
        tmpl = cred.get('intent_template', '')
        if not (iu.startswith('rttp://') and '/' not in iu[7:] and '.' in iu[7:]
                and tmpl == 'rttp://*.' + iu[7:].split('.', 1)[1]):
            return False, 'intent_template_bad', {}
        intent = iu[7:].split('.', 1)[0]
        if not HASH_INTENT.match(intent):
            return False, 'intent_syntax_bad', {}
        if intent != hashlib.sha256(('%s|%s' % (receipt.get('prefix', ''), receipt.get('asn', ''))).encode('ascii')).hexdigest()[:8]:
            return False, 'intent_subject_mismatch', {}
        if cred.get('scope') != 'rpki/*' or not str(receipt.get('subject', '')).startswith('rpki/'):
            return False, 'subject_out_of_scope', {}
        if not (isinstance(seq_alloc, list) and isinstance(seal_seq, int) and seq_alloc[0] <= seal_seq <= seq_alloc[1]):
            return False, 'seq_out_of_alloc', {}
        rs = _route_shard(iu)
        if rs != receipt.get('route_shard'):
            return False, 'route_shard_bad', {}
        if receipt.get('address') != 'iqa://' + rs + '.forge.iqa':
            return False, 'address_pairing_bad', {}
        if fp[:16] != receipt.get('scoped_fp'):
            return False, 'scoped_fp_mismatch', {}
        body = {k: v for k, v in receipt.items() if k not in ('sig', 'address', 'canonical_digest')}
        if hashlib.sha256(canonical(body)).hexdigest() != receipt.get('canonical_digest'):
            return False, 'canonical_digest_bad', {}
        rsig = dict(receipt); rsig.pop('address', None); rsig.pop('sig', None)
        if not E.verify(scoped_pub, canonical(rsig), bytes.fromhex(receipt['sig'])):
            return False, 'record_sig_bad', {}
        extras.update(intent_uri=iu, route_shard=rs, canonical_digest=receipt.get('canonical_digest'))
        return True, 'VERIFIED', extras

    # legacy v:1 / v:2 four steps
    if seal_seq is not None:
        if not isinstance(seq_alloc, list) or not (seq_alloc[0] <= seal_seq <= seq_alloc[1]):
            return False, 'seq_out_of_alloc', {}
    if fp[:16] != receipt.get('scoped_fp'):
        return False, 'scoped_fp_mismatch', {}
    if not str(receipt.get('subject', '')).startswith('rpki/'):
        return False, 'subject_out_of_scope', {}
    rs = dict(receipt); rsig = bytes.fromhex(rs.pop('sig')); addr = rs.pop('address', '')
    if not E.verify(scoped_pub, canonical(rs), rsig):
        return False, 'record_sig_bad', {}
    if addr != 'iqa://' + hashlib.sha256(canonical(rs)).hexdigest()[:32] + '.forge.iqa':
        return False, 'address_derive_bad', {}
    return True, 'VERIFIED', extras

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
                   '/credential.json': 'credential.json', '/root_pub.hex': 'root_pub.hex',
                   '/favicon.svg': 'favicon.svg'}
        if p in mapping:
            fp = os.path.join(HERE, mapping[p])
            if os.path.isfile(fp):
                ctypes = {'/style.css': 'text/css; charset=utf-8', '/favicon.svg': 'image/svg+xml',
                          '/root_pub.hex': 'text/plain; charset=utf-8', '/credential.json': 'application/json; charset=utf-8'}
                return self._send(200, open(fp, 'rb').read(), ctypes.get(p, 'text/html; charset=utf-8'))
        self._send(404, {'error': 'not found'})

    def do_POST(self):
        p = self.path.split('?', 1)[0]
        try:
            n = int(self.headers.get('Content-Length', 0))
            obj = json.loads(self.rfile.read(n).decode('utf-8'))
        except Exception as e:
            return self._send(400, {'error': 'bad json', 'detail': str(e)[:100]})
        if p == '/api/seal':
            if not str(obj.get('subject', '')).startswith('rpki/') or not obj.get('prefix') or not obj.get('asn'):
                return self._send(403, {'error': 'scope_refused'})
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
            ok, why, extras = verify_offline(receipt)
            return self._send(200, {'ok': ok, 'why': why, 'organ_stamp': 'IQA Organ Stamp (delegated)',
                                    'seal_seq': receipt.get('seal_seq'), 'seq_alloc': CRED.get('seq_alloc'),
                                    'scope': CRED.get('scope'), 'serial': CRED.get('serial'),
                                    'prefix': receipt.get('prefix'), 'asn': receipt.get('asn'), **extras})
        self._send(404, {'error': 'not found'})

if __name__ == '__main__':
    print('[rpki-prod] http://127.0.0.1:8132/', flush=True)
    ThreadingHTTPServer(('127.0.0.1', 8132), H).serve_forever()
