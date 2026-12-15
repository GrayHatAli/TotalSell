<script lang="ts">
	import { onDestroy } from 'svelte';
	import { BrowserMultiFormatReader, type IScannerControls } from '@zxing/browser';
	import { createEventDispatcher } from 'svelte';
	import { t } from '$lib/i18n';
	import { cameraErrorKey, normalizeBarcode } from '$lib/barcode';
	import ErrorBanner from '$lib/components/ErrorBanner.svelte';

	const dispatch = createEventDispatcher();

	let videoEl: HTMLVideoElement;
	let reader: BrowserMultiFormatReader | null = null;
	let controls: IScannerControls | null = null;
	let scanning = false;
	let starting = false;
	let error = '';
	let manualCode = '';

	/**
	 * Scanning requires a user gesture: browsers are far more willing to show
	 * the camera permission prompt from a direct click than from an automatic
	 * onMount() call.
	 */
	async function startScanning() {
		error = '';
		if (!navigator.mediaDevices?.getUserMedia) {
			error = t('barcode.unsupported');
			return;
		}
		starting = true;
		try {
			reader = new BrowserMultiFormatReader();

			// Best effort: pick a video input device. This list can legitimately
			// be EMPTY the very first time a site is visited, before the user has
			// granted camera permission (enumerateDevices() only lists non-default
			// devices once permission is granted). So we must NOT treat "empty
			// list" as "no camera". decodeFromVideoDevice() without an id falls
			// back to getUserMedia({ video: { facingMode: 'environment' } }),
			// which triggers the permission prompt and only errors with
			// NotFoundError when no camera actually exists.
			let deviceId: string | undefined;
			try {
				const devices = await BrowserMultiFormatReader.listVideoInputDevices();
				deviceId = devices[0]?.deviceId || undefined;
			} catch {
				deviceId = undefined;
			}

			controls = await reader.decodeFromVideoDevice(deviceId, videoEl, (result) => {
				if (result) {
					dispatch('scanned', normalizeBarcode(result.getText()));
					stopScanning();
				}
			});
			scanning = true;
		} catch (e) {
			error = t(`barcode.${cameraErrorKey(e)}`);
			stopScanning();
		} finally {
			starting = false;
		}
	}

	function stopScanning() {
		try {
			controls?.stop();
		} catch {
			// ignore cleanup errors
		}
		controls = null;
		reader = null;
		scanning = false;
		starting = false;
	}

	/** The fallback for denied cameras, missing hardware and damaged labels. */
	function submitManual() {
		const code = normalizeBarcode(manualCode);
		if (!code) {
			error = t('barcode.manualEmpty');
			return;
		}
		error = '';
		manualCode = '';
		stopScanning();
		dispatch('scanned', code);
	}

	onDestroy(() => {
		stopScanning();
	});
</script>

<div class="space-y-3">
	{#if error}
		<ErrorBanner message={error} compact />
	{/if}
	<video bind:this={videoEl} class="w-full rounded border" style="max-height: 240px;">
		<track kind="captions" />
	</video>
	<div class="flex items-center justify-between gap-2">
		<button class="btn btn-sm btn-primary" on:click={startScanning} disabled={scanning || starting}>
			{#if starting}<span class="loading-ring me-2"></span>{/if}
			{t('barcode.start')}
		</button>
		<button class="btn btn-sm variant-soft-error" on:click={stopScanning} disabled={!scanning}>
			{t('common.cancel')}
		</button>
	</div>
	<form class="flex items-end gap-2" on:submit|preventDefault={submitManual}>
		<label class="flex-1 space-y-1">
			<span class="text-sm font-medium">{t('barcode.manualLabel')}</span>
			<input
				class="input w-full"
				bind:value={manualCode}
				placeholder={t('barcode.manualPlaceholder')}
				autocomplete="off"
				inputmode="numeric"
			/>
		</label>
		<button class="btn btn-sm btn-primary" type="submit" disabled={!manualCode.trim()}>
			{t('barcode.manualSubmit')}
		</button>
	</form>
</div>
