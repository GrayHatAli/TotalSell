<script lang="ts">
	interface Props {
		columns: number;
		rows?: number;
	}

	let { columns, rows = 3 }: Props = $props();
</script>

{#each Array(rows) as _}
	<tr>
		{#each Array(columns) as __}
			<td><div class="skeleton h-5 w-full"></div></td>
		{/each}
	</tr>
{/each}
