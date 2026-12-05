<script lang="ts">
	import { t } from '$lib/i18n';

	export let title: string;
	export let size = 'max-w-md';
	export let busy = false;
	export let onCancel: () => void;
	export let onConfirm: () => void;
</script>

<div class="modal-overlay">
	<div class="modal-panel {size} p-6" role="dialog" aria-modal="true">
		<h2 class="text-lg font-bold">{title}</h2>
		<div class="mt-4 space-y-4">
			<slot />
		</div>
		<div class="mt-6 flex justify-end gap-2">
			<button class="btn" on:click={onCancel} disabled={busy}>{t('common.cancel')}</button>
			<button class="btn btn-primary" on:click={onConfirm} disabled={busy}>
				{busy ? t('common.saving') : t('common.save')}
			</button>
		</div>
	</div>
</div>
