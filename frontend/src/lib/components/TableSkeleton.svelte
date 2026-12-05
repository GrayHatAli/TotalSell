<script lang="ts">
	export let columns: number;
	export let rows = 3;
</script>

{#each Array(rows) as _}
	<tr>
		{#each Array(columns) as __}
			<td><div class="skeleton h-5 w-full"></div></td>
		{/each}
	</tr>
{/each}
