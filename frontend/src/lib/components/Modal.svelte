<script lang="ts">
	import { t } from '#lib/i18n';

	interface Props {
		title: string;
		size?: string;
		busy?: boolean;
		onCancel: () => void;
		onConfirm: () => void;
		children?: import('svelte').Snippet;
	}

	let {
		title,
		size = 'max-w-md',
		busy = false,
		onCancel,
		onConfirm,
		children
	}: Props = $props();
</script>

<div class="modal-overlay">
	<div class="modal-panel {size} p-6" role="dialog" aria-modal="true">
		<h2 class="text-lg font-bold">{title}</h2>
		<div class="mt-4 space-y-4">
			{@render children?.()}
		</div>
		<div class="mt-6 flex justify-end gap-2">
			<button class="btn" onclick={onCancel} disabled={busy}>{t('common.cancel')}</button>
			<button class="btn btn-primary" onclick={onConfirm} disabled={busy}>
				{busy ? t('common.saving') : t('common.save')}
			</button>
		</div>
	</div>
</div>
