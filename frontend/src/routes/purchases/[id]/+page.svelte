<script lang="ts">
	import { page } from '$app/state';
	import InvoiceDetail from '#lib/components/InvoiceDetail.svelte';
</script>

<InvoiceDetail kind="purchase" id={Number(page.params.id)} />
