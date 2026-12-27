'use strict';
'require baseclass';
'require ui';

const releaseVersion = '26.12.26_XR10000';
const targetRelease = 'XWRT ' + releaseVersion.replace('_', ' ') + ' R20';
const feedbackFilename = releaseVersion + '_feedback.zip';
const relayOrigin = 'https://xwrt-feedback.xwrt-relay.workers.dev';
const emailStorageKey = 'xwrt-feedback-email';
const nameStorageKey = 'xwrt-feedback-name';
const encoder = new TextEncoder();
const dialogStyles = `
.modal.xwrt-feedback-dialog,
.modal.xwrt-feedback-success {
    position: absolute;
    inset: 50% auto auto 50%;
    transform: translate(-50%, -50%);
    box-sizing: border-box;
    min-width: 0;
    max-height: calc(100% - 2rem);
    margin: 0;
    overflow: auto;
}
.modal.xwrt-feedback-dialog {
    width: min(840px, calc(100% - 2rem));
    max-width: none;
    padding: 1.2rem 1.35rem .85rem;
}
.modal.xwrt-feedback-success {
    width: max-content;
    max-width: calc(100% - 2rem);
    padding: 1rem 1.35rem;
}
.xwrt-feedback-success > h4 {
    margin: 0;
}
.xwrt-feedback-dialog .xwrt-feedback-label {
    font-weight: 600;
}
.xwrt-feedback-dialog .xwrt-feedback-identity {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: .75rem;
    margin-bottom: .8rem;
}
.xwrt-feedback-dialog .xwrt-feedback-identity input {
    box-sizing: border-box;
    min-width: 0;
}
.xwrt-feedback-dialog .xwrt-feedback-options {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: .45rem .75rem;
}
.xwrt-feedback-dialog .xwrt-feedback-options label {
    display: flex;
    align-items: flex-start;
    gap: .35rem;
    overflow-wrap: anywhere;
}
.xwrt-feedback-dialog .xwrt-feedback-options input {
    flex-shrink: 0;
    margin-top: .15em;
}
.xwrt-feedback-dialog > .xwrt-feedback-actions,
.xwrt-feedback-dialog .xwrt-feedback-actions-end {
    display: flex;
    align-items: flex-start;
    gap: .45rem;
}
.xwrt-feedback-dialog > .xwrt-feedback-actions {
    justify-content: space-between;
    flex-wrap: nowrap;
}
.xwrt-feedback-dialog .xwrt-feedback-actions-end {
    flex-wrap: wrap;
    justify-content: flex-end;
}
`;
const english = {
    link: 'Write to the developer',
    email: 'Your e-mail',
    name: 'Your name',
    enterEmail: 'Enter your e-mail address.',
    enterName: 'Enter your name.',
    enterMessage: 'Enter your message.',
    verificationFailed: 'Could not verify this submission. Try sending it again.',
    challengeLabel: 'Background verification',
    sending: 'Sending your message to the developer…',
    sent: 'Message sent successfully.',
    send: 'Send',
    sendHelp: 'Send shares your contact details, message, and selected logs with the developer on Telegram.',
    unconfigured: 'Telegram delivery is not connected yet.',
    noLogs: 'None of the selected logs are available.',
    invalidFeedback: 'Check the contact details and message.',
    unconfirmed: 'Could not send your message.',
    subject: 'Subject',
    message: 'Message',
    logs: 'Logs for the attachment',
    sources: ['System log', 'Kernel and hardware', 'Updates and packages', 'Service logs'],
    body: 'Category:\n\nWhat happened?\n\nWhen did it happen?\n\nHow can it be reproduced?\n',
    collecting: 'Preparing logs…',
    empty: 'Select at least one group of logs.',
    unavailable: 'Logs are unavailable. Reload LuCI and try again.',
    ready: 'File ready. Check its contents before sending.',
    archive: 'Download logs',
    cancel: 'Close',
    temperature: 'Temperature °C',
};
const russian = {
    link: 'Написать разработчику',
    email: 'Ваш e-mail',
    name: 'Ваше имя',
    enterEmail: 'Введите ваш e-mail.',
    enterName: 'Введите ваше имя.',
    enterMessage: 'Введите текст сообщения.',
    verificationFailed: 'Не удалось пройти проверку. Попробуйте отправить снова.',
    challengeLabel: 'Фоновая проверка',
    sending: 'Отправляем сообщение разработчику…',
    sent: 'Сообщение успешно отправлено.',
    send: 'Отправить',
    sendHelp: 'По кнопке «Отправить» контакты, сообщение и выбранные журналы будут отправлены разработчику в Telegram.',
    unconfigured: 'Отправка в Telegram ещё не подключена.',
    noLogs: 'Выбранные журналы недоступны.',
    invalidFeedback: 'Проверьте контакты и текст сообщения.',
    unconfirmed: 'Не удалось отправить сообщение.',
    subject: 'Тема',
    message: 'Текст сообщения',
    logs: 'Журналы для вложения',
    sources: ['Системный журнал', 'Ядро и оборудование', 'Обновления и пакеты', 'Журналы служб'],
    body: 'Категория:\n\nЧто произошло?\n\nКогда это произошло?\n\nКак повторить?\n',
    collecting: 'Собираем логи…',
    empty: 'Выберите хотя бы одну группу журналов.',
    unavailable: 'Журналы недоступны. Обновите LuCI и попробуйте снова.',
    ready: 'Файл готов. Проверьте его содержимое перед отправкой.',
    archive: 'Скачать логи',
    cancel: 'Закрыть',
    temperature: 'Температура °C',
};

function language() {
    return /^ru(?:[-_]|$)/i.test(document.documentElement.lang) ? russian : english;
}

function savedContact(key) {
    try { return localStorage.getItem(key) ?? ''; }
    catch (error) { return ''; }
}

function rememberContact(key, value) {
    try {
        localStorage.setItem(key, value);
    } catch (error) {
        // Sending works without browser storage.
    }
}

function crc32(data) {
    let crc = 0xffffffff;
    for (const byte of data) {
        crc ^= byte;
        for (let bit = 0; bit < 8; bit++)
            crc = (crc >>> 1) ^ ((crc & 1) ? 0xedb88320 : 0);
    }
    return (crc ^ 0xffffffff) >>> 0;
}

function zipFiles(files) {
    const localParts = [];
    const directoryParts = [];
    const now = new Date();
    const date = ((now.getFullYear() - 1980) << 9) | ((now.getMonth() + 1) << 5) | now.getDate();
    const time = (now.getHours() << 11) | (now.getMinutes() << 5) | (now.getSeconds() >> 1);
    let offset = 0;
    let directoryLength = 0;

    for (const file of files) {
        const name = encoder.encode(file.name);
        const contents = encoder.encode(file.contents);
        const checksum = crc32(contents);
        const local = new DataView(new ArrayBuffer(30));
        local.setUint32(0, 0x04034b50, true);
        local.setUint16(4, 20, true);
        local.setUint16(10, time, true);
        local.setUint16(12, date, true);
        local.setUint32(14, checksum, true);
        local.setUint32(18, contents.length, true);
        local.setUint32(22, contents.length, true);
        local.setUint16(26, name.length, true);
        localParts.push(local.buffer, name, contents);

        const central = new DataView(new ArrayBuffer(46));
        central.setUint32(0, 0x02014b50, true);
        central.setUint16(4, 20, true);
        central.setUint16(6, 20, true);
        central.setUint16(12, time, true);
        central.setUint16(14, date, true);
        central.setUint32(16, checksum, true);
        central.setUint32(20, contents.length, true);
        central.setUint32(24, contents.length, true);
        central.setUint16(28, name.length, true);
        central.setUint32(42, offset, true);
        directoryParts.push(central.buffer, name);

        offset += local.byteLength + name.length + contents.length;
        directoryLength += central.byteLength + name.length;
    }

    const end = new DataView(new ArrayBuffer(22));
    end.setUint32(0, 0x06054b50, true);
    end.setUint16(8, files.length, true);
    end.setUint16(10, files.length, true);
    end.setUint32(12, directoryLength, true);
    end.setUint32(16, offset, true);
    return new Blob([...localParts, ...directoryParts, end.buffer], { type: 'application/zip' });
}

function download(blob, filename) {
    const url = URL.createObjectURL(blob);
    const link = E('a', { href: url, download: filename });
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 10000);
}

function button(label, type, callback) {
    return E('button', { type: 'button', class: 'btn cbi-button cbi-button-' + type, click: callback }, label);
}

function showFeedback(trigger) {
    const t = language();
    const email = E('input', { id: 'xwrt-feedback-email', type: 'email', autocomplete: 'email',
        spellcheck: 'false', maxlength: 254, style: 'width:100%;margin-top:.25rem',
        value: savedContact(emailStorageKey) });
    const name = E('input', { id: 'xwrt-feedback-name', type: 'text', autocomplete: 'name',
        maxlength: 100, style: 'width:100%;margin-top:.25rem', value: savedContact(nameStorageKey) });
    const subject = E('input', { id: 'xwrt-feedback-subject', type: 'text', maxlength: 130,
        style: 'width:100%;margin-top:.25rem', value: targetRelease });
    const body = E('textarea', { id: 'xwrt-feedback-message', rows: 7, maxlength: 24000,
        style: 'width:100%;margin-top:.25rem;resize:vertical' }, t.body);
    const options = ['system', 'kernel', 'updates', 'services'].map((name, i) => {
        const input = E('input', { type: 'checkbox', id: 'xwrt-feedback-' + name, checked: 'checked' });
        return { name, input, label: E('label', { for: input.id }, [input, E('span', {}, t.sources[i])]) };
    });
    const status = E('p', { role: 'status', 'aria-live': 'polite', style: 'margin-bottom:.5rem' });
    const close = new AbortController();
    const currentSubject = () => subject.value.trim() || targetRelease;

    function dismiss() {
        close.abort();
        ui.hideModal();
        trigger.blur();
    }

    function feedbackParams() {
        const params = new URLSearchParams({ token: L.env.token });
        for (const option of options) {
            if (option.input.checked)
                params.set(option.name, '1');
        }
        return params;
    }

    async function readLogs(params) {
        const response = await fetch(L.url('admin', 'xwrt-feedback', 'logs'), {
            method: 'POST', credentials: 'same-origin', cache: 'no-store', body: params,
            signal: close.signal,
        });
        if (!response.ok)
            throw new Error('HTTP ' + response.status);
        const { files } = await response.json();
        return Array.isArray(files) ? files : [];
    }

    function verifySender() {
        const lang = t === russian ? 'ru' : 'en';
        const frame = E('iframe', {
            title: t.challengeLabel, src: relayOrigin + '/challenge?lang=' + lang,
            sandbox: 'allow-scripts allow-same-origin',
            'aria-hidden': 'true', tabindex: -1,
            style: 'position:absolute;width:1px;height:1px;border:0;clip-path:inset(50%);pointer-events:none',
            referrerpolicy: 'no-referrer',
        });
        return new Promise((resolve, reject) => {
            const listeners = new AbortController();
            const finish = (token) => {
                window.clearTimeout(timeout);
                listeners.abort();
                frame.remove();
                if (token)
                    resolve(token);
                else
                    reject(new Error('Verification did not complete'));
            };
            const timeout = window.setTimeout(() => finish(), 20000);
            const options = { signal: listeners.signal };
            close.signal.addEventListener('abort', () => finish(), options);
            frame.addEventListener('error', () => finish(), options);
            window.addEventListener('message', event => {
                if (event.origin !== relayOrigin || event.source !== frame.contentWindow ||
                    event.data?.type !== 'xwrt-feedback-verification')
                    return;
                const token = event.data.token;
                finish(typeof token === 'string' && token.length <= 2048 ? token : null);
            }, options);
            document.body.appendChild(frame);
        });
    }

    async function send() {
        const from = email.value.trim();
        if (!from) {
            status.textContent = t.enterEmail;
            email.focus();
            return;
        }
        if (!email.reportValidity())
            return;
        if (!name.value.trim()) {
            status.textContent = t.enterName;
            name.focus();
            return;
        }
        if (!body.value.trim()) {
            status.textContent = t.enterMessage;
            body.focus();
            return;
        }
        if (!options.some(option => option.input.checked)) {
            status.textContent = t.empty;
            return;
        }

        const params = feedbackParams();
        const report = {
            email: from, name: name.value.trim(), subject: currentSubject(),
            message: body.value.trim(), lang: t === russian ? 'ru' : 'en',
        };

        sendButton.disabled = archiveButton.disabled = true;
        status.textContent = t.sending;
        try {
            report.files = await readLogs(params);
            if (!report.files.length) {
                status.textContent = t.noLogs;
                return;
            }
            if (close.signal.aborted)
                return;
            report.verification = await verifySender().catch(() => null);
            if (!report.verification) {
                status.textContent = t.verificationFailed;
                return;
            }
            const response = await fetch(relayOrigin + '/feedback', {
                method: 'POST', credentials: 'omit', cache: 'no-store', redirect: 'error',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(report),
            });
            const result = await response.json();
            if (response.ok && result.ok === true) {
                rememberContact(emailStorageKey, report.email);
                rememberContact(nameStorageKey, report.name);
                if (!close.signal.aborted && status.isConnected) {
                    const dialog = ui.showModal(t.sent, [], 'xwrt-feedback-success');
                    const heading = dialog.firstElementChild;
                    window.setTimeout(() => {
                        if (dialog.firstElementChild === heading &&
                            document.body.classList.contains('modal-overlay-active'))
                            dismiss();
                    }, 2000);
                }
                return;
            }
            status.textContent = ({
                unconfigured: t.unconfigured,
                invalid_feedback: t.invalidFeedback,
                verification_failed: t.verificationFailed,
            })[result.error] ?? t.unconfirmed;
        } catch {
            status.textContent = t.unconfirmed;
        } finally {
            sendButton.disabled = archiveButton.disabled = false;
        }
    }

    async function prepare() {
        if (!options.some(option => option.input.checked)) {
            status.textContent = t.empty;
            return;
        }
        sendButton.disabled = archiveButton.disabled = true;
        status.textContent = t.collecting;
        try {
            const files = await readLogs(feedbackParams());
            if (!files.length)
                throw new Error('No matching logs');

            files.unshift({ name: 'release.txt', contents: 'Target: ' + targetRelease +
                '\nRunning release: ' + targetRelease +
                '\nCollected: ' + new Date().toISOString() + '\n' });
            const zip = zipFiles(files);
            download(zip, feedbackFilename);
            status.textContent = t.ready;
        } catch (error) {
            status.textContent = t.unavailable;
            console.warn('XWRT feedback preview:', error.message);
        } finally {
            sendButton.disabled = archiveButton.disabled = false;
        }
    }

    const archiveButton = button(t.archive, 'neutral', prepare);
    const sendButton = button(t.send, 'positive', send);
    const closeButton = button(t.cancel, 'neutral', dismiss);
    closeButton.setAttribute('data-modal-cancel', '');
    const footer = E('div', { class: 'button-row xwrt-feedback-actions' }, [
        closeButton,
        E('div', { class: 'xwrt-feedback-actions-end' }, [archiveButton, sendButton]),
    ]);
    ui.showModal(t.link, [
        E('div', { class: 'xwrt-feedback-identity' }, [
            E('div', {}, [E('label', { for: email.id, class: 'xwrt-feedback-label' }, t.email), email]),
            E('div', {}, [E('label', { for: name.id, class: 'xwrt-feedback-label' }, t.name), name]),
        ]),
        E('div', { style: 'margin-bottom:.8rem' }, [
            E('label', { for: subject.id, class: 'xwrt-feedback-label' }, t.subject), subject,
        ]),
        E('div', { style: 'margin-bottom:.65rem' }, [
            E('label', { for: body.id, class: 'xwrt-feedback-label' }, t.message), body,
        ]),
        E('fieldset', { style: 'margin:0 0 .6rem;padding:0;border:0' },
            [E('legend', { class: 'xwrt-feedback-label', style: 'font-size:inherit;margin-bottom:.3rem' }, t.logs),
                E('div', { class: 'xwrt-feedback-options' }, options.map(option => option.label))]),
        E('p', { class: 'cbi-value-description', style: 'margin-bottom:.5rem' }, t.sendHelp),
        status, footer,
    ], 'xwrt-feedback-dialog');
    (email.value ? name : email).focus({ preventScroll: true });
}

async function getTemperatures() {
    try {
        const response = await fetch(L.url('admin', 'xwrt-feedback', 'temperatures'), {
            credentials: 'same-origin', cache: 'no-store',
        });
        return response.ok ? await response.json() : {};
    } catch (error) {
        return {};
    }
}

function temperatureRow(values) {
    const display = metric => Number.isInteger(values?.[metric]) ? String(values[metric]) : '—';
    return [language().temperature, 'CPU: ' + display('cpu') +
        ' / Ethernet: ' + display('ethernet') + ' / Wi‑Fi: ' + display('wifi')];
}

function mount() {
    const link = document.getElementById('xwrt-feedback-link');
    if (!link || !L.env.token)
        return;

    if (!document.getElementById('xwrt-feedback-dialog-styles'))
        document.head.appendChild(E('style', { id: 'xwrt-feedback-dialog-styles' }, dialogStyles));

    const t = language();
    link.textContent = t.link;
    link.href = '#xwrt-feedback';
    link.addEventListener('click', event => {
        if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button !== 0)
            return;
        event.preventDefault();
        showFeedback(link);
    });
    link.hidden = false;
}

return baseclass.extend({ mount, getTemperatures, temperatureRow });
