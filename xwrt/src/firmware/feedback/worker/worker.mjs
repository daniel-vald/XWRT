import { DurableObject } from 'cloudflare:workers';
import { zipFiles } from './zip.mjs';

const encoder = new TextEncoder();
const releaseVersion = '26.12.26_XR10000';
const targetRelease = 'XWRT ' + releaseVersion.replace('_', ' ') + ' R20';
const supportedReleases = new Set([targetRelease, targetRelease.replace(/R20$/, 'R21')]);
const feedbackFilename = releaseVersion + '_feedback.zip';
const maxRequest = 2_500_000;
const maxFile = 280_000;
const maxArchive = 1_600_000;
const allowedFiles = new Set([
    'system.log', 'kernel.log', 'apk.log', 'ota-extroot.log',
    'openclash.log', 'openclash-start.log', 'adguardhome.log', 'fail2ban.log',
    'dvproxy-watchdog.log', 'dvproxy-control.log', 'dvproxy.log',
]);

export class FeedbackSequence extends DurableObject {
    constructor(ctx, env) {
        super(ctx, env);
        ctx.storage.sql.exec(`
            CREATE TABLE IF NOT EXISTS feedback_sequence (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                last_number INTEGER NOT NULL
            )
        `);
    }

    next() {
        return this.ctx.storage.sql.exec(`
            INSERT INTO feedback_sequence (id, last_number) VALUES (1, 1)
            ON CONFLICT (id) DO UPDATE SET last_number = last_number + 1
            RETURNING last_number
        `).one().last_number;
    }
}

function json(status, result) {
    return Response.json(result, { status, headers: { 'Cache-Control': 'no-store' } });
}

function fail(status, error) {
    return json(status, { ok: false, error });
}

function authorized(request, secret) {
    const expected = encoder.encode('Bearer ' + secret);
    const actual = encoder.encode(request.headers.get('Authorization') ?? '');
    if (expected.length !== actual.length)
        return false;
    return crypto.subtle.timingSafeEqual(expected, actual);
}

class TelegramError extends Error {
    constructor(stage, reason, retryAfter = 0) {
        super('Telegram request failed');
        this.stage = stage;
        this.reason = reason;
        this.retryAfter = retryAfter;
    }
}

async function telegram(env, method, body, fetcher, timeout = 15000) {
    let response;
    try {
        response = await fetcher('https://api.telegram.org/bot' + env.TELEGRAM_BOT_TOKEN + '/' + method, {
            method: 'POST',
            redirect: 'manual',
            signal: AbortSignal.timeout(timeout),
            ...(body instanceof FormData ? { body } : {
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(body),
            }),
        });
    } catch (error) {
        const reason = error?.name === 'TimeoutError' ? 'timeout' : 'connection';
        throw new TelegramError(method, reason);
    }
    const output = await response.json().catch(() => null);
    if (!response.ok) {
        const retryAfter = response.status === 429 ? output?.parameters?.retry_after : 0;
        throw new TelegramError(method, 'http_' + response.status,
            Number.isInteger(retryAfter) && retryAfter > 0 ? retryAfter : 0);
    }
    if (output?.ok !== true)
        throw new TelegramError(method, 'invalid_response');
    return output.result;
}

async function verify(env, fetcher) {
    const [bot, chat] = await Promise.all([
        telegram(env, 'getMe', {}, fetcher),
        telegram(env, 'getChat', { chat_id: env.TELEGRAM_CHAT_ID }, fetcher),
    ]);
    if (bot.username?.toLowerCase() !== 'xwrt_bot' ||
        chat.type !== 'private' || String(chat.id) !== env.TELEGRAM_CHAT_ID)
        return fail(502, 'telegram_destination');

    return json(200, { ok: true, bot: bot.username, type: chat.type });
}

async function readPayload(request) {
    const length = Number(request.headers.get('Content-Length'));
    if (!Number.isSafeInteger(length) || length < 1 || length > maxRequest || !request.body)
        return null;
    const buffer = new Uint8Array(length);
    const reader = request.body.getReader();
    let offset = 0;
    for (;;) {
        const { done, value } = await reader.read();
        if (done)
            break;
        if (offset + value.length > length) {
            await reader.cancel();
            return null;
        }
        buffer.set(value, offset);
        offset += value.length;
    }
    if (offset !== length)
        return null;
    try {
        return JSON.parse(new TextDecoder('utf-8', { fatal: true }).decode(buffer));
    } catch {
        return null;
    }
}

function challenge(request, env) {
    if (!/^[a-z0-9_-]+$/i.test(env.TURNSTILE_SITE_KEY ?? ''))
        return fail(503, 'unconfigured');
    const lang = new URL(request.url).searchParams.get('lang') === 'ru' ? 'ru' : 'en';
    const nonce = crypto.randomUUID();
    const html = `<!doctype html>
<html lang="${lang}">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${lang === 'ru' ? 'Проверка Cloudflare' : 'Cloudflare verification'}</title>
<style nonce="${nonce}">body{margin:0}</style>
<div id="verification"></div>
<script nonce="${nonce}">
const reply = token => parent.postMessage({ type: 'xwrt-feedback-verification', token }, '*');
function loadVerification() {
    turnstile.render('#verification', {
        sitekey: '${env.TURNSTILE_SITE_KEY}',
        action: 'xwrt_feedback',
        language: '${lang}',
        callback: reply,
        'error-callback': () => reply(null),
        'expired-callback': () => reply(null),
        'timeout-callback': () => reply(null),
        'unsupported-callback': () => reply(null),
    });
}
</script>
<script nonce="${nonce}" src="https://challenges.cloudflare.com/turnstile/v0/api.js?onload=loadVerification&render=explicit" defer></script>
</html>`;
    return new Response(html, {
        headers: {
            'Content-Type': 'text/html; charset=utf-8',
            'Cache-Control': 'no-store',
            'Referrer-Policy': 'no-referrer',
            'X-Content-Type-Options': 'nosniff',
            'Content-Security-Policy': "default-src 'none'; script-src 'nonce-" + nonce +
                "' https://challenges.cloudflare.com; style-src 'nonce-" + nonce +
                "'; frame-src https://challenges.cloudflare.com; connect-src https://challenges.cloudflare.com;" +
                " base-uri 'none'; form-action 'none'",
        },
    });
}

async function verifiedSender(data, env, fetcher) {
    if (!validField(data.verification, 2048))
        return false;
    const response = await fetcher('https://challenges.cloudflare.com/turnstile/v0/siteverify', {
        method: 'POST',
        redirect: 'manual',
        signal: AbortSignal.timeout(5000),
        body: new URLSearchParams({ secret: env.TURNSTILE_SECRET, response: data.verification }),
    });
    if (!response.ok)
        return false;
    const result = await response.json();
    return result.success === true && result.action === 'xwrt_feedback' &&
        result.hostname === env.TURNSTILE_HOSTNAME;
}

function validField(value, limit, multiline = false) {
    const invalid = multiline ? /[\u0000-\u0008\u000B\u000C\u000E-\u001F]/ : /[\u0000-\u001F]/;
    return typeof value === 'string' && value.length <= limit && !!value.trim() && !invalid.test(value);
}

function validPayload(data) {
    if (!data || !validField(data.name, 100) || !validField(data.email, 254) ||
        !/^[^\s@]+@[^\s@]+$/.test(data.email) || !validField(data.subject, 130) ||
        !validField(data.message, 24000, true) || !Array.isArray(data.files) ||
        !data.files.length || data.files.length > allowedFiles.size)
        return false;

    const seen = new Set();
    let total = 0;
    for (const file of data.files) {
        if (!file || !allowedFiles.has(file.name) || seen.has(file.name) || typeof file.contents !== 'string')
            return false;
        const size = encoder.encode(file.contents).length;
        if (size > maxFile)
            return false;
        total += size;
        seen.add(file.name);
    }
    return total <= maxArchive;
}

function firstFragment(text, limit) {
    if (text.length <= limit)
        return text;
    const window = text.slice(0, limit);
    const boundaries = [
        /\r?\n[^\S\r\n]*\r?\n/g,
        /\r?\n/g,
        /[.!?…][»”"')\]]*(?=\s)/g,
        /[ \t]+/g,
    ];
    for (const boundary of boundaries) {
        const last = Array.from(window.matchAll(boundary)).at(-1);
        if (last && last.index >= limit - 240)
            return window.slice(0, last.index + last[0].length);
    }

    // Keep an emoji or another combining sequence together across a hard break.
    const segment = new Intl.Segmenter().segment(text).containing(limit);
    if (segment.index > 0)
        return text.slice(0, segment.index);
    // A single cluster can exceed Telegram's limit (for example 10,000 accents).
    return /[\uD800-\uDBFF]/.test(window.at(-1)) ? window.slice(0, -1) : window;
}

function headingEntities(title, heading) {
    const entities = [{ type: 'blockquote', offset: 0, length: heading.length }];
    if (heading.length > title.length) {
        const offset = title.length + 1;
        entities.push({ type: 'bold', offset, length: heading.length - offset });
    }
    return entities;
}

async function sendWithRateLimit(env, method, body, fetcher, deadline, pause) {
    for (;;) {
        const timeLeft = deadline - Date.now();
        if (timeLeft < 1000)
            throw new TelegramError(method, 'timeout');
        try {
            return await telegram(env, method, body, fetcher, Math.min(timeLeft, 12000));
        } catch (error) {
            const wait = error.retryAfter * 1000 + 100;
            if (!(error.retryAfter > 0) || wait + 1000 >= deadline - Date.now())
                throw error;
            await pause(wait);
        }
    }
}

async function deliver(data, number, env, fetcher, pause) {
    const now = new Date();
    const files = data.files.slice();
    const message = data.message.trim();
    const russian = data.lang === 'ru';
    const title = 'Feedback#' + number;
    const partSeparator = ' • ';
    const release = supportedReleases.has(data.release) ? data.release : targetRelease;
    let header = title + '\n';
    let captionHeader = header;
    const entities = [];
    const subject = data.subject.trim();
    const fields = [
        [russian ? 'Имя' : 'Name', data.name.trim(), true],
        ['Email', data.email, false],
        [russian ? 'Тема' : 'Subject', subject, supportedReleases.has(subject)],
    ];
    for (const [label, value, keepTogether] of fields) {
        const prefix = label + ':';
        entities.push({ type: 'bold', offset: captionHeader.length, length: prefix.length });
        header += prefix + ' ' + value + '\n';
        captionHeader += prefix + (keepTogether ? '\u2009' : ' ');
        if (label === 'Email')
            entities.push({ type: 'email', offset: captionHeader.length, length: value.length });
        const captionValue = keepTogether
            ? value.replace(/[\s\u0085]/g, '\u202f').replaceAll('-', '\u2011')
            : value;
        captionHeader += captionValue + '\n';
    }
    const messageLabel = russian ? 'Сообщение:' : 'Message:';
    entities.push({ type: 'bold', offset: captionHeader.length, length: messageLabel.length });
    header += messageLabel + '\n';
    captionHeader += messageLabel + '\n';

    const parts = [message];
    if (captionHeader.length + message.length > 1024) {
        captionHeader += '\n';
        let digits = 1;
        do {
            const numberWidth = digits++;
            parts.length = 0;
            let limit = 1024 - captionHeader.length - partSeparator.length - 2 - numberWidth;
            for (let rest = message; rest;) {
                const fragment = firstFragment(rest, limit);
                parts.push(fragment.trim());
                rest = rest.slice(fragment.length).trimStart();
                limit = 4096 - title.length - partSeparator.length - 2 * numberWidth - 3;
            }
        } while (String(parts.length).length >= digits);
        files.unshift({ name: 'message.txt', contents: header + message + '\n' });
    }
    const numberedTitle = index => title + partSeparator + index + '/' + parts.length;
    const captionTitle = parts.length > 1 ? numberedTitle(1) : title;
    const extraTitleLength = captionTitle.length - title.length;
    for (const entity of entities)
        entity.offset += extraTitleLength;
    entities.unshift(...headingEntities(title, captionTitle));
    const caption = captionTitle + captionHeader.slice(title.length) + parts[0];
    files.unshift({
        name: 'release.txt',
        contents: 'Target: ' + release + '\nRunning release: ' + release + '\nCollected: ' +
            now.toISOString() + '\n',
    });
    const form = new FormData();
    form.set('chat_id', env.TELEGRAM_CHAT_ID);
    form.set('caption', caption);
    form.set('caption_entities', JSON.stringify(entities));
    form.set('document', zipFiles(files, now), feedbackFilename);
    const deadline = now.getTime() + 40000;
    const sent = await sendWithRateLimit(env, 'sendDocument', form, fetcher, deadline, pause);
    if (parts.length > 1) {
        try {
            for (let index = 1; index < parts.length; index++) {
                if (deadline - Date.now() < 4100)
                    return json(200, { ok: true, textInZip: true });
                await pause(3100);
                const heading = numberedTitle(index + 1);
                await sendWithRateLimit(env, 'sendMessage', {
                    chat_id: env.TELEGRAM_CHAT_ID,
                    reply_parameters: { message_id: sent.message_id },
                    text: heading + '\n\n' + parts[index],
                    entities: headingEntities(title, heading),
                }, fetcher, deadline, pause);
            }
        } catch {
            // The first message already contains the full report in its archive.
            return json(200, { ok: true, textInZip: true });
        }
    }
    return json(200, { ok: true });
}

async function route(request, env, fetcher = (url, options) => fetch(url, options),
                             pause = ms => new Promise(resolve => setTimeout(resolve, ms))) {
    const { pathname } = new URL(request.url);
    if (pathname === '/challenge' && request.method === 'GET')
        return challenge(request, env);
    const verifying = pathname === '/verify' && request.method === 'GET';
    if (!verifying && !(pathname === '/feedback' && request.method === 'POST'))
        return fail(404, 'not_found');
    if (verifying && (!env.FEEDBACK_RELAY_SECRET || !authorized(request, env.FEEDBACK_RELAY_SECRET)))
        return fail(401, 'unauthorized');
    if (!env.TELEGRAM_BOT_TOKEN || !/^[1-9]\d{0,15}$/.test(env.TELEGRAM_CHAT_ID ?? ''))
        return fail(503, 'unconfigured');

    try {
        if (verifying)
            return await verify(env, fetcher);
        if (!env.TURNSTILE_SECRET || !env.TURNSTILE_HOSTNAME || !env.FEEDBACK_SEQUENCE)
            return fail(503, 'unconfigured');
        if (!/^application\/json(?:\s*;|$)/i.test(request.headers.get('Content-Type') ?? ''))
            return fail(415, 'content_type');
        const data = await readPayload(request);
        if (!validPayload(data))
            return fail(400, 'invalid_feedback');
        if (!await verifiedSender(data, env, fetcher))
            return fail(403, 'verification_failed');
        const number = await env.FEEDBACK_SEQUENCE.getByName('feedback').next();
        return await deliver(data, number, env, fetcher, pause);
    } catch (error) {
        if (verifying && error instanceof TelegramError) {
            return json(502, {
                ok: false, error: 'telegram_request', method: error.stage, reason: error.reason,
            });
        }
        return fail(502, 'delivery_unconfirmed');
    }
}

export async function handle(request, env, fetcher, pause) {
    const feedback = new URL(request.url).pathname === '/feedback';
    const allowOrigin = 'Access-Control-Allow-Origin';
    if (feedback && request.method === 'OPTIONS') {
        return new Response(null, { status: 204, headers: {
            [allowOrigin]: '*',
            'Access-Control-Allow-Methods': 'POST',
            'Access-Control-Allow-Headers': 'Content-Type',
            'Access-Control-Max-Age': '600',
        } });
    }
    const response = await route(request, env, fetcher, pause);
    if (feedback && request.method === 'POST')
        response.headers.set(allowOrigin, '*');
    return response;
}

export default { fetch(request, env) { return handle(request, env); } };
