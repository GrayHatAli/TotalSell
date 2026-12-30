<script lang="ts">
	
	interface Props {
		// `compact` is the tighter variant used inside forms and dialogs.
		message: string;
		compact?: boolean;
	}

	let { message, compact = false }: Props = $props();
</script>

<div
	class="bg-error-100 dark:bg-error-900/30 border border-error-300 dark:border-error-700 text-error-700 dark:text-error-300 text-sm {compact
		? 'p-2 rounded'
		: 'p-3 rounded-lg'}"
>
	{message}
</div>
