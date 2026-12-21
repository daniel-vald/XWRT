#!/usr/bin/env python3
"""Check the actual packaged firewall4 reconciler against synthetic device sets."""

import argparse
from pathlib import Path
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('fw4', type=Path)
    parser.add_argument('ucode', type=Path)
    args = parser.parse_args()
    source = args.fw4.read_text()
    start = source.index('flowtable_devices_changed: function() {')
    end = source.index('\n\tcheck_set_types: function()', start)
    function = source[start:end].rstrip().rstrip(',')
    program = '''
let desired, current;
function to_array(value) { return value ?? []; }
function nft_json_command() {
    return current == null ? [] : [{flowtable:{family:'inet', table:'fw4', name:'ft', dev:current}}];
}
let model = {resolve_offload_devices: function() { return desired; },
''' + function + '''};
function check(wanted, actual, expected) {
    desired = wanted;
    current = actual;
    if (model.flowtable_devices_changed() != expected)
        die('Unexpected result for ' + sprintf('%J / %J', desired, current));
}
check(['wan','lan2','wl0.0-ap0'], ['wan','wl0.0-ap0'], true);
check(['wan','wl0.0-ap0'], ['wan','lan2','wl0.0-ap0'], true);
check(['lan2','wan','wl0.0-ap0'], ['wan','wl0.0-ap0','lan2'], false);
check(['wan','wl0.0-ap0.sta*'], ['wan','wl0.0-ap0.sta*'], false);
check(['wan'], null, true);
check([], null, false);
print('Flowtable: missing, stale, reordered, WDS and initial devices passed\\n');
'''
    subprocess.run([args.ucode, '-e', program], check=True)
    assert 'const wireless_uevent_re = /(^|\\n)DEVTYPE=wlan(\\n|$)/;' in source


if __name__ == '__main__':
    main()
