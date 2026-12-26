import { t } from '$lib/i18n';

// The seed creates these accounts with English names. Translate them at display
// time only while the name is still the default, so admin renames are kept.
const DEFAULT_ACCOUNT_NAMES: Record<string, { en: string; key: string }> = {
	'1110': { en: 'Cash', key: 'accounts.cash' },
	'1120': { en: 'Bank Accounts', key: 'accounts.bankAccounts' },
	'1130': { en: 'Accounts Receivable', key: 'accounts.accountsReceivable' },
	'1140': { en: 'Inventory', key: 'accounts.inventory' },
	'1150': { en: 'Tax Receivable', key: 'accounts.taxReceivable' },
	'2110': { en: 'Accounts Payable', key: 'accounts.accountsPayable' },
	'2120': { en: 'Tax Payable', key: 'accounts.taxPayable' },
	'3100': { en: "Owner's Equity", key: 'accounts.ownersEquity' },
	'3200': { en: 'Retained Earnings', key: 'accounts.retainedEarnings' },
	'4100': { en: 'Sales Revenue', key: 'accounts.salesRevenue' },
	'5100': { en: 'Cost of Goods Sold', key: 'accounts.costOfGoodsSold' },
	'5200': { en: 'Operating Expenses', key: 'accounts.operatingExpenses' },
	'5230': { en: 'Shipping Expense', key: 'accounts.shippingExpense' },
	'5300': { en: 'Purchase Discounts', key: 'accounts.purchaseDiscounts' }
};

const ACCOUNT_TYPE_KEYS: Record<string, string> = {
	ASSET: 'accounts.typeAsset',
	LIABILITY: 'accounts.typeLiability',
	EQUITY: 'accounts.typeEquity',
	REVENUE: 'accounts.typeRevenue',
	EXPENSE: 'accounts.typeExpense'
};

export function accountName(account: { code: string; name: string }): string {
	const entry = DEFAULT_ACCOUNT_NAMES[account.code];
	if (entry && account.name === entry.en) {
		return t(entry.key);
	}
	return account.name;
}

export function accountTypeLabel(type: string): string {
	const key = ACCOUNT_TYPE_KEYS[type];
	return key ? t(key) : type;
}
