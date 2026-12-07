'use strict';
'require view';
'require fs';
'require ui';

function compareVersions(left, right) {
	const a = left.match(/\d+/g).map(Number);
	const b = right.match(/\d+/g).map(Number);
	for (let i = 0; i < Math.max(a.length, b.length); i++) {
		const difference = (a[i] || 0) - (b[i] || 0);
		if (difference)
			return difference;
	}
	return 0;
}

function renderValue(value) {
	return value || '暂未取得版本信息';
}

return view.extend({
	handleSaveApply: null,
	handleSave: null,
	handleReset: null,

	load() {
		return fs.exec('/usr/libexec/ax1800-firmware-check');
	},

	render(result) {
		const fields = {};
		for (const line of (result.stdout || '').trim().split('\n')) {
			const separator = line.indexOf(' ');
			if (separator > 0) {
				const field = line.slice(0, separator);
				(fields[field] ||= []).push(line.slice(separator + 1));
			}
		}
		const installed = (fields.installed || [''])[0].trim().replace(' ', '-r');
		const upstream = (fields.upstream || []).sort(compareVersions).pop();
		const candidate = (fields.candidate || []).sort(compareVersions).pop();
		const repository = (fields.repository || [])[0];
		let project = renderValue(candidate);
		if (candidate && repository) {
			const suffix = installed && compareVersions(candidate, installed) > 0 ? '（有新构建）' : '';
			project = E('a', {
				href: 'https://github.com/' + repository + '/releases/tag/' + candidate,
				target: '_blank',
				rel: 'noopener noreferrer'
			}, candidate + suffix);
		} else if (!repository) {
			project = '此镜像尚未绑定 GitHub 仓库';
		}
		return E('div', {}, [
			E('h2', {}, '固件更新检测'),
			E('div', { class: 'cbi-section' }, [
				E('p', {}, ['当前构建 ', renderValue(installed)]),
				E('p', {}, ['ImmortalWrt 官方稳定版 ', renderValue(upstream)]),
				E('p', {}, ['AX1800 Pro 最新候选版 ', project]),
				E('button', {
					class: 'btn cbi-button-action',
					click: ui.createHandlerFn(this, () => window.location.reload())
				}, '重新检查')
			])
		]);
	}
});
