#!/usr/bin/env python3
"""Exercise the Auto WAN timeout and port move paths without a live network."""

import argparse
import json
from pathlib import Path
import subprocess
import tempfile
import time

PORTS = ('wan', 'lan2', 'lan3', 'lan4', 'lan10g', 'sfp')
FAKE = '''#!/usr/bin/env python3
import fcntl, json, os, sys, time
from pathlib import Path
root = Path(os.environ['FAKE_ROOT'])
cmd = Path(sys.argv[0]).name
args = sys.argv[1:]
if cmd == 'sleep':
    time.sleep(0.06)
    sys.exit(0)
if cmd == 'logger' or cmd == 'xwrt-wan-led':
    sys.exit(0)
if cmd == 'uci':
    if args == ['show', 'network']:
        print("network.bridge.name='br-lan'")
        sys.exit(0)
    values = {'network.wan.xwrt_autowan': '1', 'network.lan.device': 'br-lan',
              'network.bridge.xwrt_autowan': '1', 'network.wan.proto': 'pppoe',
              'network.wan.xwrt_wan_mac': '02:00:00:00:00:01'}
    v = values.get(args[-1])
    if v:
        print(v)
        sys.exit(0)
    sys.exit(1)
if cmd == 'jsonfilter':
    print(json.load(sys.stdin).get('device', ''))
    sys.exit(0)
if cmd == 'ip':
    if len(args) == 6 and args[4] == 'address':
        (root / 'sys' / args[3] / 'address').write_text(args[5] + '\\n')
    sys.exit(0)
with (root / 'state.lock').open('w') as lock:
    fcntl.flock(lock, fcntl.LOCK_EX)
    state_file = root / 'state.json'
    state = json.loads(state_file.read_text())
    def save():
        state_file.write_text(json.dumps(state))
    if cmd == 'ubus':
        interface, action = args[3].split('.')[-1], args[4]
        if action == 'status':
            print(json.dumps({'device': state['active']}))
            sys.exit(0)
        port = json.loads(args[5])['name']
        state['events'].append([interface, action, port])
        if interface == 'wan':
            state['active'] = port if action == 'add_device' else ''
        else:
            member = root / 'sys/br-lan/brif' / port
            if action == 'add_device':
                member.touch()
            else:
                member.unlink(missing_ok=True)
        save()
        sys.exit(0)
    if cmd == 'xwrt-wan-probe':
        port = args[0]
        values = state['probes'].get(port, [1])
        result = values.pop(0) if len(values) > 1 else values[0]
        state['events'].append(['probe', port, result])
        save()
        sys.exit(result)
raise SystemExit(cmd)
'''


def wait_for(condition, message, proc):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise AssertionError(f'Auto WAN exited early: {message}')
        try:
            if condition():
                return
        except (FileNotFoundError, json.JSONDecodeError):
            pass
        time.sleep(0.05)
    raise AssertionError(message)


def test(shell, source, move=False):
    with tempfile.TemporaryDirectory(prefix='xwrt-autowan-test-') as tmp:
        root = Path(tmp)
        sysfs = root / 'sys'
        (sysfs / 'br-lan/brif').mkdir(parents=True)
        for index, port in enumerate(PORTS, 1):
            p = sysfs / port
            p.mkdir()
            (p / 'carrier').write_text(('1' if port == 'lan10g' else '0') + '\n')
            (p / 'carrier_down_count').write_text('0\n')
            (p / 'address').write_text(f'02:00:00:00:00:{index:02x}\n')
        state = root / 'state.json'
        state.write_text(json.dumps({'active': 'lan10g', 'events': [],
                                     'probes': {'lan10g': [1, 0] if not move else [1], 'lan4': [0]}}))
        bin_dir = root / 'bin'
        bin_dir.mkdir()
        dispatch = bin_dir / 'dispatch'
        dispatch.write_text(FAKE)
        dispatch.chmod(0o755)
        for command in ('uci', 'ubus', 'ip', 'jsonfilter', 'logger', 'sleep', 'xwrt-wan-probe', 'xwrt-wan-led'):
            (bin_dir / command).symlink_to(dispatch)
        script = root / 'autowan'
        text = source.read_text().replace('/sys/class/net', str(sysfs)).replace('/var/run/xwrt-autowan', str(root / 'run'))
        text = text.replace('/etc/xwrt-autowan.last_wan', str(root / 'last_wan'))
        text = text.replace('/usr/libexec/xwrt-wan-probe', str(bin_dir / 'xwrt-wan-probe'))
        text = text.replace('/usr/libexec/xwrt-wan-led', str(bin_dir / 'xwrt-wan-led'))
        script.write_text(text)
        import os
        env = os.environ | {'FAKE_ROOT': str(root), 'PATH': str(bin_dir) + ':' + os.environ['PATH']}
        with (root / 'log').open('w+') as log:
            proc = subprocess.Popen([*shell, str(script)], env=env, stdout=log, stderr=log)
            try:
                read = lambda: json.loads(state.read_text())
                wait_for(lambda: (root / 'last_wan').read_text() == 'lan10g\n', 'initial port saved', proc)
                (sysfs / 'lan10g/carrier').write_text('0\n')
                (sysfs / 'lan10g/carrier_down_count').write_text('1\n')
                wait_for(lambda: read()['active'] == '', 'WAN detached', proc)
                (sysfs / 'lan10g/carrier').write_text('1\n')
                if move:
                    (sysfs / 'lan4/carrier').write_text('1\n')
                    wait_for(lambda: read()['active'] == 'lan4', 'WAN moved to port 4', proc)
                    wait_for(lambda: (sysfs / 'br-lan/brif/lan10g').exists(), 'former WAN joins LAN', proc)
                else:
                    wait_for(lambda: read()['active'] == 'lan10g', 'recovered after first probe timeout', proc)
                    assert ['lan', 'add_device', 'lan10g'] not in read()['events']
                    assert ['probe', 'lan10g', 1] in read()['events']
                    assert ['probe', 'lan10g', 0] in read()['events']
                assert (root / 'last_wan').read_text().strip() == ('lan4' if move else 'lan10g')
            except BaseException:
                log.seek(0)
                print(log.read())
                print(state.read_text())
                raise
            finally:
                proc.terminate()
                proc.wait(timeout=5)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--shell', nargs='+', default=['/bin/sh'])
    args = parser.parse_args()
    test(args.shell, args.source)
    test(args.shell, args.source, move=True)
    print('Auto WAN: delayed reconnect and port transfer passed')
