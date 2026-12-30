<script lang="ts">
	type ChartPoint = { x: string; y: number };
	type ChartSeries = { name: string; color: string; points: ChartPoint[] };

	interface Props {
		series?: ChartSeries[];
		xLabel?: (iso: string) => string;
		height?: number;
	}

	let { series = [], xLabel = (iso) => iso.slice(0, 10), height = 220 }: Props = $props();

	const width = 640;
	const padL = 60;
	const padR = 16;
	const padT = 14;
	const padB = 28;

	let all = $derived(series.flatMap((s) => s.points));
	let times = $derived(all.map((p) => Date.parse(p.x)).filter((n) => !Number.isNaN(n)));
	let minX = $derived(times.length ? Math.min(...times) : 0);
	let maxX = $derived(times.length ? Math.max(...times) : 1);
	let ys = $derived(all.map((p) => p.y));
	let rawMinY = $derived(ys.length ? Math.min(...ys) : 0);
	let rawMaxY = $derived(ys.length ? Math.max(...ys) : 1);
	let padY = $derived(rawMaxY === rawMinY ? Math.max(1, Math.abs(rawMaxY) * 0.1) : (rawMaxY - rawMinY) * 0.08);
	let minY = $derived(rawMinY - padY);
	let maxY = $derived(rawMaxY + padY);

	function px(iso: string, fallbackIndex: number): number {
		const t = Date.parse(iso);
		const span = maxX - minX;
		if (Number.isNaN(t) || span === 0) {
			return padL + (width - padL - padR) / 2;
		}
		return padL + ((t - minX) / span) * (width - padL - padR);
	}

	function py(y: number): number {
		const usable = height - padT - padB;
		return padT + (1 - (y - minY) / (maxY - minY)) * usable;
	}

	function pathFor(s: ChartSeries): string {
		return s.points
			.map((p, i) => `${i === 0 ? 'M' : 'L'} ${px(p.x, i).toFixed(1)} ${py(p.y).toFixed(1)}`)
			.join(' ');
	}

	function fmt(v: number): string {
		return v.toLocaleString(undefined, { maximumFractionDigits: 2 });
	}

	let firstTime = $derived(times.length ? times.reduce((a, b) => Math.min(a, b)) : null);
	let lastTime = $derived(times.length ? times.reduce((a, b) => Math.max(a, b)) : null);
</script>

{#if all.length === 0}
	<p class="text-sm text-gray-500 dark:text-gray-400">—</p>
{:else}
	<div class="space-y-2">
		<div class="flex flex-wrap gap-4 text-sm">
			{#each series as s (s.name)}
				<span class="inline-flex items-center gap-2">
					<span class="inline-block w-3 h-3 rounded-full" style={`background:${s.color}`}></span>
					{s.name}
				</span>
			{/each}
		</div>
		<svg viewBox={`0 0 ${width} ${height}`} class="w-full h-auto" role="img" aria-label={series.map((s) => s.name).join(', ')}>
			<line x1={padL} y1={padT} x2={padL} y2={height - padB} class="stroke-gray-300 dark:stroke-gray-600" stroke-width="1" />
			<line x1={padL} y1={height - padB} x2={width - padR} y2={height - padB} class="stroke-gray-300 dark:stroke-gray-600" stroke-width="1" />
			<text x={padL - 6} y={padT + 4} text-anchor="end" class="fill-gray-500 text-[10px]">{fmt(maxY)}</text>
			<text x={padL - 6} y={(padT + height - padB) / 2 + 4} text-anchor="end" class="fill-gray-500 text-[10px]">{fmt((maxY + minY) / 2)}</text>
			<text x={padL - 6} y={height - padB + 4} text-anchor="end" class="fill-gray-500 text-[10px]">{fmt(minY)}</text>
			{#if firstTime !== null && lastTime !== null}
				<text x={padL} y={height - 8} text-anchor="start" class="fill-gray-500 text-[10px]">{xLabel(new Date(firstTime).toISOString())}</text>
				<text x={width - padR} y={height - 8} text-anchor="end" class="fill-gray-500 text-[10px]">{xLabel(new Date(lastTime).toISOString())}</text>
			{/if}
			{#each series as s (s.name)}
				{#if s.points.length > 1}
					<path d={pathFor(s)} fill="none" stroke={s.color} stroke-width="2" />
				{/if}
				{#each s.points as p, i (i)}
					<circle cx={px(p.x, i)} cy={py(p.y)} r="3.5" fill={s.color}>
						<title>{s.name}: {fmt(p.y)} — {xLabel(p.x)}</title>
					</circle>
				{/each}
			{/each}
		</svg>
	</div>
{/if}
