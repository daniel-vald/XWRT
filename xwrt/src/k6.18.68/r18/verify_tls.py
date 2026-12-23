#!/usr/bin/env python3
"""Exercise the R18 image's ARM64 HTTPS clients in a disposable Ubuntu chroot."""

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import shutil
import ssl
import subprocess
import tempfile
from threading import Thread


SITES = ('https://downloads.openwrt.org/', 'https://github.com/', 'https://ya.ru/')


def command(*args):
    subprocess.run(args, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def run(root, *args, valid=True, tls_error=None):
    result = subprocess.run(['chroot', root, *args], stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, timeout=90)
    print(f'{args[0]} {args[-1]}: exit {result.returncode}\n{result.stdout}', flush=True)
    if valid:
        if result.returncode:
            raise RuntimeError('Expected successful HTTPS verification')
    elif not result.returncode or tls_error not in result.stdout:
        raise RuntimeError('Expected TLS certificate rejection')


def create_certificates(work):
    ca_key, ca = work / 'ca.key', work / 'ca.pem'
    command('openssl', 'req', '-new', '-x509', '-newkey', 'rsa:2048', '-nodes',
            '-keyout', ca_key, '-out', ca, '-days', '1', '-subj', '/CN=XWRT TLS test CA',
            '-addext', 'basicConstraints=critical,CA:TRUE')
    for name in ('localhost', 'wrong.test'):
        key, request, cert = (work / f'{name}.{extension}' for extension in ('key', 'csr', 'pem'))
        command('openssl', 'req', '-new', '-newkey', 'rsa:2048', '-nodes', '-keyout', key,
                '-out', request, '-subj', f'/CN={name}')
        extensions = work / 'extensions'
        extensions.write_text(f'basicConstraints=CA:FALSE\nsubjectAltName=DNS:{name}\nextendedKeyUsage=serverAuth\n')
        command('openssl', 'x509', '-req', '-in', request, '-CA', ca, '-CAkey', ca_key,
                '-CAcreateserial', '-out', cert, '-days', '1', '-extfile', extensions)
    return ca


def check_local(root, work, name, trusted, valid):
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            requests.append(self.path)
            payload = b'XWRT TLS verification\n'
            self.send_response(200)
            self.send_header('Content-Length', str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *_):
            pass

    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(work / f'{name}.pem', work / f'{name}.key')
    with ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
        server.socket = context.wrap_socket(server.socket, server_side=True)
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            url = f'https://localhost:{server.server_port}'
            options = ['--ca-certificate=/tmp/test-ca.pem'] if trusted else []
            run(root, '/bin/uclient-fetch', '-T', '10', '-O', '/tmp/tls-result', *options,
                url + '/test', valid=valid,
                tls_error='hostname does not match' if trusted else 'Invalid SSL certificate')
            if valid:
                if (root / 'tmp/tls-result').read_bytes() != b'XWRT TLS verification\n':
                    raise RuntimeError('HTTPS response did not match')
            else:
                # Neither the rejected hostname nor an untrusted CA may receive an HTTP request.
                if requests:
                    raise RuntimeError('HTTP request reached a rejected TLS peer')
                repositories = root / 'tmp/test-repositories'
                repositories.write_text(url + '/packages.adb\n')
                run(root, '/usr/bin/apk', '--repositories-file', '/tmp/test-repositories',
                    '--no-cache', 'update', valid=False, tls_error='TLS:')
                if requests:
                    raise RuntimeError('APK sent HTTP data to a rejected TLS peer')
        finally:
            server.shutdown()
            worker.join()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('squashfs', type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='xwrt-tls-') as directory:
        work = Path(directory)
        root = work / 'root'
        subprocess.run(['unsquashfs', '-no-progress', '-d', root, args.squashfs], check=True)
        (root / 'tmp').mkdir(exist_ok=True)
        shutil.copyfile('/etc/resolv.conf', root / 'tmp/resolv.conf')
        (root / 'etc/hosts').write_text('127.0.0.1 localhost\n')
        for site in SITES:
            run(root, '/bin/uclient-fetch', '-T', '20', '-O', '/tmp/tls-result', site)
        run(root, '/usr/bin/apk', '--no-cache', 'update')

        ca = create_certificates(work)
        shutil.copyfile(ca, root / 'tmp/test-ca.pem')
        check_local(root, work, 'localhost', trusted=False, valid=False)
        # Trust the temporary CA only in the extracted test tree, never in the image.
        with (root / 'etc/ssl/certs/ca-certificates.crt').open('ab') as bundle:
            bundle.write(ca.read_bytes())
        check_local(root, work, 'localhost', trusted=True, valid=True)
        check_local(root, work, 'wrong.test', trusted=True, valid=False)
    print('HTTPS and rejected-peer tests passed.')


if __name__ == '__main__':
    main()
