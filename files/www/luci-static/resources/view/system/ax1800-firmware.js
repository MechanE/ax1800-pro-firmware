'use strict';
'require view';
'require fs';
'require ui';

const upstreamPattern = /^\d+\.\d+\.\d+$/;
const buildPattern = /^(\d+\.\d+\.\d+)-r[1-9]\d*$/;
const tagPattern = /^ax1800-v(\d+\.\d+\.\d+-r[1-9]\d*)$/;

function compareVersions(left, right) {
	const a = left.split(/\.|-r/).map(Number);
	const b = right.split(/\.|-r/).map(Number);
	for (let i = 0; i < Math.max(a.length, b.length); i++) {
		const difference = (a[i] || 0) - (b[i] || 0);
		if (difference)
			return difference;
	}
	return 0;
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
		const installed = (fields.installed || [''])[0].trim().replace(/\s+/, '-r');
		const local = buildPattern.exec(installed);
		const upstream = (fields.upstream || []).filter(version => upstreamPattern.test(version))
			.sort(compareVersions).pop();
		const candidates = (fields.candidate || []).map(tag => tagPattern.exec(tag)).filter(Boolean);
		const latest = candidates.sort((a, b) => compareVersions(a[1], b[1])).pop();
		const repository = (fields.repository || [])[0];
		let project = '暂未取得项目发布版本，可稍后重试。';
		let releaseLink;
		if (!repository) {
			project = '此镜像尚未绑定 GitHub 仓库。';
		} else if (latest) {
			const [tag, version] = latest;
			if (!local) {
				project = version + '（本机版本未知，无法判断是否可更新）';
			} else {
				const order = compareVersions(version, local[0]);
				if (order > 0) {
					project = version + '（有可用更新）';
					releaseLink = E('a', {
						href: 'https://github.com/' + repository + '/releases/tag/' + tag,
						target: '_blank',
						rel: 'noopener noreferrer'
					}, '查看新版发布说明');
				} else if (order === 0) {
					project = version + '（已是最新发布版）';
				} else {
					project = version + '（早于当前构建，无需升级）';
				}
			}
		}
		const projectRow = ['AX1800 Pro 最新发布 ', project];
		if (releaseLink)
			projectRow.push(' ', releaseLink);
		const upstreamNew = upstream && local && compareVersions(upstream, local[1]) > 0;
		return E('div', {}, [
			E('h2', {}, '固件更新检测'),
			E('div', { class: 'cbi-section' }, [
				E('p', {}, ['当前安装 ', local ? local[0] : '暂未识别本机版本']),
				E('p', {}, projectRow),
				E('p', {}, ['ImmortalWrt 上游稳定版 ', upstream || '暂未取得版本信息',
					upstreamNew ? '（上游有新版本）' : '']),
				E('p', {}, '上游版本仅供参考。升级请使用 AX1800 Pro 项目发布的镜像。'),
				E('button', {
					class: 'btn cbi-button-action',
					click: ui.createHandlerFn(this, () => window.location.reload())
				}, '重新检查')
			])
		]);
	}
});
