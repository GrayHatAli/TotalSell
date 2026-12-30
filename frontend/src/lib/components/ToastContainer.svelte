<script lang="ts">
	import { toast } from '#lib/stores/toast';
	import type { Toast as ToastItem } from '#lib/stores/toast';
	import Toast from './Toast.svelte';
	import { onMount } from 'svelte';

	let toasts: ToastItem[] = $state([]);
	let unsubscribe: () => void;

	onMount(() => {
		unsubscribe = toast.subscribe((value) => {
			toasts = value;
		});
	});

	function handleClose(id: string) {
		toast.dismiss(id);
	}
</script>

{#if toasts.length > 0}
	<!-- Bottom inline-end corner: bottom-left in Persian (rtl), bottom-right in English. -->
	<div class="fixed bottom-4 end-4 z-50 space-y-2 pointer-events-none">
		{#each toasts as toastItem (toastItem.id)}
			<div class="pointer-events-auto">
				<Toast
					id={toastItem.id}
					message={toastItem.message}
					title={toastItem.title}
					type={toastItem.type}
					duration={toastItem.duration ?? 3000}
					placement="bottom"
					onclose={handleClose}
				/>
			</div>
		{/each}
	</div>
{/if}
