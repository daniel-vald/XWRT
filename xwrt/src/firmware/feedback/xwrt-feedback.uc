import { glob, mkdtemp, popen, readfile, rmdir, stat, unlink, writefile } from 'fs';

function json_reply(http, payload) {
    http.prepare_content('application/json; charset=utf-8');
    http.header('Cache-Control', 'no-store');
    printf('%J', payload);
}

function degrees(path) {
    let raw = trim(readfile(path) ?? '');
    if (!match(raw, /^-?[0-9]+$/))
        return null;
    let value = int(raw);
    if (value < -40000 || value > 150000)
        return null;
    return int(value < 0 ? (value - 500) / 1000 : (value + 500) / 1000);
}

function highest(current, value) {
    return value == null ? current : current == null ? value : max(current, value);
}

function temperatures() {
    let result = { cpu: null, ethernet: null, wifi: null };
    for (let dir in glob('/sys/class/thermal/thermal_zone*')) {
        if (match(trim(readfile(dir + '/type') ?? ''), /^cpu[0-9]+-thermal$/))
            result.cpu = highest(result.cpu, degrees(dir + '/temp'));
    }
    for (let dir in glob('/sys/class/hwmon/hwmon*')) {
        let name = trim(readfile(dir + '/name') ?? '');
        if (name == '90000mdio100')
            result.ethernet = degrees(dir + '/temp1_input');
        if (name == 'ath12k_hwmon')
            result.wifi = highest(result.wifi, degrees(dir + '/temp1_input'));
    }
    json_reply(http, result);
}

const sources = [
    { group: 'system', name: 'system.log', command: '/sbin/logread | /usr/bin/tail -c 262144' },
    { group: 'kernel', name: 'kernel.log', command: '/bin/dmesg -r | /usr/bin/tail -c 262144' },
    { group: 'updates', name: 'apk.log', path: '/var/log/apk.log' },
    { group: 'updates', name: 'ota-extroot.log', command: "/sbin/logread | /bin/grep -Ei 'xwrt-(ota|extroot|upgrade)|sysupgrade' | /usr/bin/tail -c 98304" },
    { group: 'services', name: 'openclash.log', path: '/tmp/openclash.log' },
    { group: 'services', name: 'openclash-start.log', path: '/tmp/openclash_start.log' },
    { group: 'services', name: 'adguardhome.log', command: "/sbin/logread | /bin/grep -i AdGuardHome | /usr/bin/tail -c 98304" },
    { group: 'services', name: 'fail2ban.log', path: '/var/log/fail2ban.log' },
    { group: 'services', name: 'dvproxy-watchdog.log', path: '/etc/dvproxy/logs/dvproxy-watchdog.log' },
    { group: 'services', name: 'dvproxy-control.log', path: '/etc/dvproxy/logs/dvproxy-control.log' },
    { group: 'services', name: 'dvproxy.log', path: '/etc/dvproxy/logs/dvproxy.log' }
];

function scrub_log(raw) {
    let retained = [], withheld = 0;
    for (let line in split(raw, '\n')) {
        if (match(line, /password|passphrase|authorization|cookie|secret|credential|private.key|public.key|access.token|refresh.token|psk|subscription|question=|dns.query|client._?id|peer information/i)) {
            withheld++;
            continue;
        }
        line = replace(line, /[A-Za-z][A-Za-z0-9+.-]*:\/\/[^ \t"'<>]+/g, '[URL]');
        line = replace(line, /([[:xdigit:]]{2}:){5}[[:xdigit:]]{2}/g, '[MAC]');
        line = replace(line, /([0-9]{1,3}\.){3}[0-9]{1,3}/g, '[IP]');
        line = replace(line, /[[:xdigit:]:]*::[[:xdigit:]:]*|([[:xdigit:]]{1,4}:){4,7}[[:xdigit:]]{1,4}/g, '[IPv6]');
        line = replace(line, /[A-Za-z0-9._+%-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/g, '[email]');
        line = replace(line, /([A-Za-z0-9-]+\.)+[A-Za-z]{2,}([ :\/"',;\)]|$)/g, '[domain]$2');
        line = replace(line, /(ssid|hostname|target|username|owner)=("[^"]*"|[^ \t]+)/gi, '$1=[redacted]');
        push(retained, line);
    }
    if (withheld)
        push(retained, sprintf('[%d sensitive lines withheld]', withheld));
    return join('\n', retained);
}

function collect_logs() {
    let files = [];
    for (let source in sources) {
        if (http.formvalue(source.group) != '1')
            continue;
        if (source.path && stat(source.path)?.type != 'file')
            continue;
        let command = source.command ?? ('/usr/bin/tail -c 98304 ' + source.path);
        let handle = popen(command, 'r');
        if (!handle)
            continue;
        let contents = handle.read('all') ?? '';
        handle.close();
        if (length(trim(contents)))
            push(files, { name: source.name, contents: scrub_log(contents) });
    }
    return files;
}

function logs() {
    json_reply(http, { files: collect_logs() });
}

const relay_url = 'https://xwrt-feedback.xwrt-relay.workers.dev/feedback';

function send_error(status, reason, error) {
    http.status(status, reason);
    json_reply(http, { ok: false, error });
}

function relay(payload) {
    let dir = mkdtemp('/tmp/xwrt-feedback-send.XXXXXX');
    if (!dir)
        return null;
    let input = dir + '/feedback.json';
    let result;
    try {
        let body = sprintf('%J', payload);
        if (writefile(input, body) == length(body)) {
            let client = popen(
                '/usr/bin/curl -q --http1.1 ' + relay_url +
                ' --silent --show-error --noproxy "*" --proto "=https" --connect-timeout 5 --max-time 48' +
                ' --max-filesize 4096 --header "Content-Type: application/json" --data-binary @' + input +
                ' 2>/dev/null', 'r');
            if (client) {
                let output = client.read('all');
                if (client.close() == 0 && length(output))
                    result = json(output);
            }
        }
    } catch (e) {
        result = null;
    }
    unlink(input);
    rmdir(dir);
    return result;
}

function feedback_field(key) {
    let value = http.formvalue(key);
    return type(value) == 'string' ? trim(value) : '';
}

function send() {
    let name = feedback_field('name');
    let email = feedback_field('email');
    let subject = feedback_field('subject');
    let encoded = feedback_field('message');
    let message = '';
    if (length(encoded) <= 96000 && match(encoded, /^[A-Za-z0-9_-]+$/)) {
        let padding = substr('===', 0, (4 - length(encoded) % 4) % 4);
        message = b64dec(replace(replace(encoded, /-/g, '+'), /_/g, '/') + padding) ?? '';
    }
    if (!length(name) || length(name) > 400 ||
        !match(email, /^[^@[:space:]]+@[^@[:space:]]+$/) || length(email) > 1016 ||
        !length(subject) || length(subject) > 520 || !length(message) || length(message) > 72000)
        return send_error(400, 'Bad Request', 'invalid_feedback');

    let verification = feedback_field('verification');
    if (!length(verification) || length(verification) > 2048)
        return send_error(400, 'Bad Request', 'verification_failed');

    let files = collect_logs();
    if (!length(files))
        return send_error(400, 'Bad Request', 'empty_logs');

    let response = relay({ name, email, subject, message, lang: feedback_field('lang'), verification, files });
    if (response?.ok === true)
        return json_reply(http, { ok: true, textInZip: response.textInZip === true });
    if (response?.error == 'unconfigured' || response?.error == 'unauthorized')
        return send_error(503, 'Service Unavailable', 'unconfigured');
    if (response?.error == 'verification_failed')
        return send_error(400, 'Bad Request', 'verification_failed');
    if (response?.error == 'invalid_feedback')
        return send_error(400, 'Bad Request', 'invalid_feedback');
    return send_error(502, 'Bad Gateway', 'delivery_unconfirmed');
}

return { temperatures, logs, send };
