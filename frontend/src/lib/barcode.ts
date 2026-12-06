export type CameraErrorKey = 'permissionDenied' | 'noCamera' | 'startFailed';

/** Scanners and keyboard wedges often pad codes; lookups must use the trimmed value. */
export function normalizeBarcode(raw: string | null | undefined): string {
	return (raw ?? '').trim();
}

/**
 * Map a camera failure to the message key the user should see. Anything we do
 * not recognise stays deliberately vague rather than dumping a DOMException.
 */
export function cameraErrorKey(error: unknown): CameraErrorKey {
	if (error instanceof DOMException || (error instanceof Error && 'name' in error)) {
		const name = (error as Error).name;
		if (name === 'NotAllowedError') return 'permissionDenied';
		if (name === 'NotFoundError' || name === 'OverconstrainedError') return 'noCamera';
	}
	return 'startFailed';
}
