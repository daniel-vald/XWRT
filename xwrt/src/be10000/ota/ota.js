'use strict';
'require fs';
'require ui';
'require baseclass';

const command = '/usr/libexec/xwrt-ota';
const uploadCommand = '/usr/libexec/xwrt-upload';
const ru = /^ru(?:-|$)/i.test(document.documentElement.lang);
const t = (english, russian) => ru ? russian : english;

async function call(action, digest) {
	const result = await fs.exec(command, digest ? [action, digest] : [action]);
	if (result.code !== 0)
		throw Object.assign(new Error(result.stderr?.trim() || t('The update operation failed.', 'Операция обновления не удалась.')), { otaFailure: true });
	return (result.stdout ?? '').trim();
}

function button(name, handler, important) {
	return E('button', {
		type: 'button',
		class: important ? 'btn cbi-button-action important' : 'btn',
		click: ui.createHandlerFn(null, handler)
	}, name);
}

function error(err, offer) {
	if (!offer) {
		ui.hideModal();
		ui.addNotification(null, E('p', {}, err.message));
		return;
	}
	ui.showModal(t('Update failed', 'Ошибка обновления'), [
		E('p', {}, err.message),
		E('div', { class: 'right' }, [
			button(_('Close'), () => ui.hideModal()), ' ',
			button(t('Retry', 'Повторить'), () => download(offer), true)
		])
	]);
}

async function install(offer) {
	const title = t('Installing updates…', 'Установка обновлений…');
	ui.showModal(title, [
		E('p', { class: 'spinning' }, t('Keep the router powered on until it restarts.',
			'Оставьте роутер включённым до завершения перезагрузки.'))
	]);
	try {
		const result = await call('install', offer.sha256);
		if (result !== 'scheduled')
			throw new Error(t('The router did not confirm the update.', 'Роутер не подтвердил запуск обновления.'));
		// The server acknowledged installation and will now reboot. Give it time to go offline.
		await new Promise(resolve => window.setTimeout(resolve, 5000));
		// If sysupgrade returned an error before rebooting, let the user retry.
		if (await call('status', offer.sha256).catch(err => {
			if (err.otaFailure) throw err;
			return 'installing';
		}) === 'installing')
			ui.awaitReconnect(window.location.host);
	} catch (err) {
		error(err, offer);
	}
}

async function download(offer) {
	const title = t('Downloading firmware…', 'Загрузка прошивки…');
	ui.showModal(title, [
		E('p', { class: 'spinning' }, t('The router is downloading and verifying the firmware. On a slow connection, the download can take a long time.',
			'Роутер загружает и проверяет прошивку. При медленном соединении загрузка может занять длительное время.'))
	]);
	try {
		await call('prepare', offer.sha256);
		const deadline = Date.now() + 3660000;
		let state;
		while ((state = await call('status', offer.sha256)) === 'running') {
			if (Date.now() >= deadline)
				throw new Error(t('The firmware download timed out.', 'Время ожидания загрузки истекло.'));
			await new Promise(resolve => window.setTimeout(resolve, 1500));
		}
		if (state !== 'ready')
			throw new Error(t('An update is already being installed.', 'Обновление уже устанавливается.'));
		ui.showModal(t('Install update?', 'Установить обновление?'), [
			E('p', {}, t('The image passed verification. The router will reboot and keep its settings.',
				'Образ прошёл проверку. Роутер перезагрузится и сохранит настройки.')),
			E('p', {}, 'XWRT %s R%d'.format(offer.version, offer.revision)),
			E('div', { class: 'right' }, [
				button(_('Cancel'), () => ui.hideModal()), ' ',
				button(t('Install update', 'Установить обновление'), () => install(offer), true)
			])
		]);
	} catch (err) {
		error(err, offer);
	}
}

return baseclass.extend({
	networkTitle: t('Online update', 'Обновление по сети'),
	label: t('Check for updates', 'Проверить обновления'),
	uploadHeading: t('Temporary file upload', 'Загрузка файла во временную папку'),
	uploadDescription: t('The file is stored in /tmp/xwrt-uploads/ until the router restarts.',
		'Файл хранится в /tmp/xwrt-uploads/ до перезагрузки роутера.'),
	uploadFieldTitle: t('Select a file to upload to /tmp', 'Выберите файл для отправки в /tmp'),
	uploadLabel: t('Upload file...', 'Загрузка файла...'),

	async upload() {
		let directory;
		try {
			const prepared = await fs.exec(uploadCommand, ['prepare']);
			if (prepared.code !== 0)
				throw new Error(t('Could not prepare the upload directory.', 'Не удалось подготовить каталог для загрузки.'));
			directory = prepared.stdout.trim();
			if (!/^\/tmp\/xwrt-uploads\/upload\.[a-zA-Z0-9]{8}$/.test(directory))
				throw new Error(t('Invalid upload directory.', 'Некорректный каталог для загрузки.'));
			const file = await ui.uploadFile(directory + '/incoming');
			const stored = await fs.exec(uploadCommand, ['finish', directory, file.name]);
			if (stored.code !== 0)
				throw new Error(stored.stderr?.trim() || t('Could not save the file.', 'Не удалось сохранить файл.'));
			directory = null;
			ui.showModal(t('File uploaded', 'Файл загружен'), [
				E('p', {}, stored.stdout.trim()),
				E('div', { class: 'right' }, [button(_('Close'), () => ui.hideModal())])
			]);
		} catch (err) {
			if (directory && /^\/tmp\/xwrt-uploads\/upload\.[a-zA-Z0-9]{8}$/.test(directory))
				await fs.exec(uploadCommand, ['discard', directory]).catch(() => {});
			error(err);
		}
	},

	async check() {
		const title = t('Checking for updates…', 'Проверка обновлений…');
		ui.showModal(title, [ E('p', { class: 'spinning' }, title) ]);
		try {
			const offer = JSON.parse(await call('check'));
			if (!offer.available) {
				const message = offer.published === false
					? t('No firmware update has been published yet.', 'Опубликованных обновлений пока нет.')
				: t('You have the current version.', 'У вас установлена актуальная версия.');
				ui.showModal(t('Updates', 'Обновления'), [
					E('p', {}, message),
					E('div', { class: 'right' }, [button(_('Close'), () => ui.hideModal())])
				]);
				return;
			}
			const size = (offer.size / 1000000).toLocaleString(document.documentElement.lang,
				{ maximumFractionDigits: 2 });
			const changes = offer.changes?.[ru ? 'ru' : 'en'];
			const items = Array.isArray(changes) ? changes.filter(item => typeof item === 'string') : [];
			ui.showModal(t('Firmware update available', 'Доступно обновление прошивки'), [
				E('p', {}, 'XWRT %s R%d · %s %s'.format(offer.version, offer.revision, size, t('MB', 'МБ'))),
				E('h4', {}, t('What’s changed', 'Список изменений')),
				items.length ? E('ul', { style: 'list-style: disc outside' }, items.map(item =>
					E('li', { style: 'color: var(--text-color-high, #000); color: light-dark(#000, #fff)' },
						E('span', { style: 'color: var(--text-color-medium, currentColor)' }, item)))) :
					E('p', {}, t('Release changes are unavailable.', 'Список изменений недоступен.')),
				E('div', { class: 'right' }, [
					button(_('Cancel'), () => ui.hideModal()), ' ',
					button(t('Download', 'Загрузить'), () => download(offer), true)
				])
			]);
		} catch (err) {
			error(err);
		}
	}
});
