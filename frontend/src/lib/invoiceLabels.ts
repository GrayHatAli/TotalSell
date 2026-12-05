import { t } from './i18n';

const statusKeys: Record<string, string> = {
	paid: 'invoice.statusPaid',
	partial: 'invoice.statusPartial',
	unpaid: 'invoice.statusUnpaid',
};

const methodKeys: Record<string, string> = {
	cash: 'payments.cash',
	bank: 'payments.bank',
	credit: 'payments.credit',
};

const movementKeys: Record<string, string> = {
	IN: 'inventory.typeIn',
	OUT: 'inventory.typeOut',
	ADJ: 'inventory.typeAdjustment',
};

// Unknown codes come from the API, so show them rather than a bare key.
export function statusLabel(status: string | null | undefined): string {
	return (status && statusKeys[status] ? t(statusKeys[status]) : status) || '—';
}

export function methodLabel(method: string | null | undefined): string {
	return (method && methodKeys[method] ? t(methodKeys[method]) : method) || '—';
}

export function movementLabel(movement: string | null | undefined): string {
	return (movement && movementKeys[movement] ? t(movementKeys[movement]) : movement) || '—';
}
