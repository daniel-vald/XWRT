"""Install the ttyd handoff and share the XWRT greeting with SSH."""

import sys
from pathlib import Path

FAILSAFE = b"[ -e /tmp/.failsafe ] && export FAILSAFE=1\n"
HANDOFF = b'''
if [ -z "${FAILSAFE:-}" ] && [ "${XWRT_TTYD_LOGIN:-}" = 1 ]; then
    . /etc/profile.d/xwrt-ttyd.sh
fi
'''
GREETING = b". /usr/libexec/xwrt-greeting.sh\n"


def configure_profile(profile):
    if profile.count(FAILSAFE) != 1:
        raise ValueError("Unexpected failsafe check in /etc/profile")
    if HANDOFF not in profile:
        profile = profile.replace(FAILSAFE, FAILSAFE + HANDOFF, 1)

    live_start = b"# Clear terminal and show custom greeting on interactive SSH login\n"
    live_end = b"# Custom dynamic prompt for BusyBox ash\n"
    if live_start in profile:
        before, _, remaining = profile.partition(live_start)
        _, separator, after = remaining.partition(live_end)
        if not separator:
            raise ValueError("Unexpected SSH greeting block")
        return before + GREETING + b"\n" + live_end + after
    if GREETING in profile:
        return profile

    stock_banner = b"[ -f /etc/banner ] && cat /etc/banner\n"
    if profile.count(stock_banner) != 1:
        raise ValueError("Unexpected stock banner in /etc/profile")
    profile = profile.replace(stock_banner, b'''if [ -n "${ZSH_VERSION:-}" ]; then
    . /usr/libexec/xwrt-greeting.sh
else
    [ -f /etc/banner ] && cat /etc/banner
fi
''', 1)
    return profile


if __name__ == "__main__":
    sys.stdout.buffer.write(configure_profile(Path(sys.argv[1]).read_bytes()))
