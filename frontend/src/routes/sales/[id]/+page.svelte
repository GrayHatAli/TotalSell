<script lang="ts">
	import { page } from '$app/stores';
	import InvoiceDetail from '$lib/components/InvoiceDetail.svelte';
</script>

<InvoiceDetail kind="sale" id={Number($page.params.id)} />
