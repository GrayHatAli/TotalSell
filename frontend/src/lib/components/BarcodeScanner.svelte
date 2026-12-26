<script lang="ts">
	import { onDestroy } from 'svelte';
	import { createEventDispatcher } from 'svelte';
	import { BrowserMultiFormatReader } from '@zxing/browser';
	import { t } from '$lib/i18n';
	import { cameraErrorKey, normalizeBarcode } from '$lib/barcode';
	import ErrorBanner from '$lib/components/ErrorBanner.svelte';

	const dispatch = createEventDispatcher();

	/** Delay between frames, so decoding never blocks the UI. */
	const SCAN_INTERVAL_MS = 150;

	interface NativeDetector {
		detect(source: CanvasImageSource): Promise<Array<{ rawValue?: string }>>;
	}

	let videoEl: HTMLVideoElement;
	let stream: MediaStream | null = null;
	let scanning = false;
	let starting = false;
	let error = '';
	let manualCode = '';

	function stopScanning() {
		starting = false;
		scanning = false;
		if (stream) {
			stream.getTracks().forEach((track) => track.stop());
			stream = null;
		}
		if (videoEl) videoEl.srcObject = null;
	}

	async function startScanning() {
		error = '';
		if (!navigator.mediaDevices?.getUserMedia) {
			error = t('barcode.unsupported');
			return;
		}
		if (starting || scanning) return;

		starting = true;
		try {
			const media = await navigator.mediaDevices.getUserMedia({
				video: {
					facingMode: { ideal: 'environment' },
					width: { ideal: 1280 },
					height: { ideal: 720 }
				},
				audio: false
			});
			// Cancelled or closed while waiting for permission.
			if (!starting) {
				media.getTracks().forEach((track) => track.stop());
				return;
			}
			stream = media;
			videoEl.srcObject = media;
			await videoEl.play();
			if (!starting) return;

			starting = false;
			scanning = true;
			void scanLoop(media);
		} catch (e) {
			stopScanning();
			error = t(`barcode.${cameraErrorKey(e)}`);
		}
	}

	function createNativeDetector(): NativeDetector | null {
		const Detector = (globalThis as { BarcodeDetector?: new () => NativeDetector }).BarcodeDetector;
		if (!Detector) return null;
		try {
			return new Detector();
		} catch {
			return null;
		}
	}

	/** One loop: the browser's native detector when it exists, ZXing otherwise. */
	async function scanLoop(session: MediaStream) {
		const canvas = document.createElement('canvas');
		const ctx = canvas.getContext('2d', { willReadFrequently: true });
		let detector = createNativeDetector();
		let reader: BrowserMultiFormatReader | null = detector ? null : new BrowserMultiFormatReader();

		while (scanning && stream === session) {
			let text = '';
			try {
				if (detector) {
					const [hit] = await detector.detect(videoEl);
					text = hit?.rawValue ?? '';
				} else if (ctx && videoEl.videoWidth) {
					if (canvas.width !== videoEl.videoWidth || canvas.height !== videoEl.videoHeight) {
						canvas.width = videoEl.videoWidth;
						canvas.height = videoEl.videoHeight;
					}
					ctx.drawImage(videoEl, 0, 0);
					text = reader!.decodeFromCanvas(canvas).getText();
				}
			} catch {
				// A frame without a barcode is normal. If the native detector itself
				// fails, switch to ZXing instead of repeating the same error.
				if (detector) {
					detector = null;
					reader = new BrowserMultiFormatReader();
				}
			}
			if (!scanning || stream !== session) return;

			const code = normalizeBarcode(text);
			if (code) {
				stopScanning();
				dispatch('scanned', code);
				return;
			}
			await new Promise((resolve) => setTimeout(resolve, SCAN_INTERVAL_MS));
		}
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

	onDestroy(stopScanning);
</script>

<div class="space-y-3">
	{#if error}
		<ErrorBanner message={error} compact />
	{/if}
	<video bind:this={videoEl} class="w-full rounded border" style="max-height: 240px;" muted playsinline>
		<track kind="captions" />
	</video>
	<div class="flex items-center justify-between gap-2">
		<button class="btn btn-sm btn-primary" on:click={startScanning} disabled={scanning || starting}>
			{#if starting}<span class="loading-ring me-2"></span>{/if}
			{t('barcode.start')}
		</button>
		<button class="btn btn-sm variant-soft-error" on:click={stopScanning} disabled={!scanning && !starting}>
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
