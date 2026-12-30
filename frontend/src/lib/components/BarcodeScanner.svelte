<script lang="ts">
	import { onDestroy } from 'svelte';
	import { BrowserMultiFormatReader } from '@zxing/browser';
	import { t } from '#lib/i18n';
	import { cameraErrorKey, normalizeBarcode } from '#lib/barcode';
	import ErrorBanner from '#lib/components/ErrorBanner.svelte';

	let { onscanned }: { onscanned?: (code: string) => void } = $props();

	/** Delay between frames, so decoding never blocks the UI. */
	const SCAN_INTERVAL_MS = 150;

	interface NativeDetector {
		detect(source: CanvasImageSource): Promise<Array<{ rawValue?: string }>>;
	}

	let videoEl: HTMLVideoElement | undefined = $state();
	let stream: MediaStream | null = null;
	let scanning = $state(false);
	let starting = $state(false);
	let error = $state('');
	let manualCode = $state('');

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
			const video = videoEl;
			if (!video) {
				media.getTracks().forEach((track) => track.stop());
				starting = false;
				return;
			}
			stream = media;
			video.srcObject = media;
			await video.play();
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
		const video = videoEl;
		if (!video) return;
		const canvas = document.createElement('canvas');
		const ctx = canvas.getContext('2d', { willReadFrequently: true });
		let detector = createNativeDetector();
		let reader: BrowserMultiFormatReader | null = detector ? null : new BrowserMultiFormatReader();

		while (scanning && stream === session) {
			let text = '';
			try {
				if (detector) {
					const [hit] = await detector.detect(video);
					text = hit?.rawValue ?? '';
				} else if (ctx && video.videoWidth) {
					if (canvas.width !== video.videoWidth || canvas.height !== video.videoHeight) {
						canvas.width = video.videoWidth;
						canvas.height = video.videoHeight;
					}
					ctx.drawImage(video, 0, 0);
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
				onscanned?.(code);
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
		onscanned?.(code);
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
		<button class="btn btn-sm btn-primary" onclick={startScanning} disabled={scanning || starting}>
			{#if starting}<span class="loading-ring me-2"></span>{/if}
			{t('barcode.start')}
		</button>
		<button class="btn btn-sm variant-soft-error" onclick={stopScanning} disabled={!scanning && !starting}>
			{t('common.cancel')}
		</button>
	</div>
	<form class="flex items-end gap-2" onsubmit={(event) => { event.preventDefault(); submitManual(); }}>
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
