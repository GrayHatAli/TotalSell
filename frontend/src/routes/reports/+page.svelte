<script lang="ts">
	import { t, locale } from '$lib/i18n';
</script>

{#key $locale}
<div class="max-w-5xl mx-auto space-y-6">
	<h1 class="text-2xl font-bold">{t('reports.title')}</h1>
	<div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
		<a href="/reports/trial-balance" class="card p-6 hover:bg-surface-200 dark:hover:bg-surface-700 transition-colors">
			<h2 class="text-lg font-semibold">{t('reports.trialBalance')}</h2>
			<p class="text-sm text-gray-500 dark:text-gray-400 mt-2">{t('reports.descriptionTrialBalance')}</p>
		</a>
		<a href="/reports/profit-loss" class="card p-6 hover:bg-surface-200 dark:hover:bg-surface-700 transition-colors">
			<h2 class="text-lg font-semibold">{t('reports.profitLoss')}</h2>
			<p class="text-sm text-gray-500 dark:text-gray-400 mt-2">{t('reports.descriptionProfitLoss')}</p>
		</a>
		<a href="/reports/balance-sheet" class="card p-6 hover:bg-surface-200 dark:hover:bg-surface-700 transition-colors">
			<h2 class="text-lg font-semibold">{t('reports.balanceSheet')}</h2>
			<p class="text-sm text-gray-500 dark:text-gray-400 mt-2">{t('reports.descriptionBalanceSheet')}</p>
		</a>
		<a href="/reports/aging" class="card p-6 hover:bg-surface-200 dark:hover:bg-surface-700 transition-colors">
			<h2 class="text-lg font-semibold">{t('reports.aging')}</h2>
			<p class="text-sm text-gray-500 dark:text-gray-400 mt-2">{t('reports.descriptionAging')}</p>
		</a>
		<a href="/reports/cash-flow" class="card p-6 hover:bg-surface-200 dark:hover:bg-surface-700 transition-colors">
			<h2 class="text-lg font-semibold">{t('reports.cashFlow')}</h2>
			<p class="text-sm text-gray-500 dark:text-gray-400 mt-2">{t('reports.descriptionCashFlow')}</p>
		</a>
		<a href="/reports/tax-summary" class="card p-6 hover:bg-surface-200 dark:hover:bg-surface-700 transition-colors">
			<h2 class="text-lg font-semibold">{t('reports.taxSummary')}</h2>
			<p class="text-sm text-gray-500 dark:text-gray-400 mt-2">{t('reports.descriptionTaxSummary')}</p>
		</a>
		<a href="/reports/sales-by-category" class="card p-6 hover:bg-surface-200 dark:hover:bg-surface-700 transition-colors">
			<h2 class="text-lg font-semibold">{t('reports.salesByCategory')}</h2>
			<p class="text-sm text-gray-500 dark:text-gray-400 mt-2">{t('reports.descriptionSalesByCategory')}</p>
		</a>
		<a href="/reports/customer-history" class="card p-6 hover:bg-surface-200 dark:hover:bg-surface-700 transition-colors">
			<h2 class="text-lg font-semibold">{t('reports.customerHistory')}</h2>
			<p class="text-sm text-gray-500 dark:text-gray-400 mt-2">{t('reports.descriptionCustomerHistory')}</p>
		</a>
		<a href="/reports/stock-movements" class="card p-6 hover:bg-surface-200 dark:hover:bg-surface-700 transition-colors">
			<h2 class="text-lg font-semibold">{t('reports.stockMovements')}</h2>
			<p class="text-sm text-gray-500 dark:text-gray-400 mt-2">{t('reports.descriptionStockMovements')}</p>
		</a>
		<a href="/reports/product-prices" class="card p-6 hover:bg-surface-200 dark:hover:bg-surface-700 transition-colors">
			<h2 class="text-lg font-semibold">{t('reports.productPriceHistory')}</h2>
			<p class="text-sm text-gray-500 dark:text-gray-400 mt-2">{t('reports.descriptionProductPriceHistory')}</p>
		</a>
		<a href="/reports/product-inventory-history" class="card p-6 hover:bg-surface-200 dark:hover:bg-surface-700 transition-colors">
			<h2 class="text-lg font-semibold">{t('reports.productInventoryHistory')}</h2>
			<p class="text-sm text-gray-500 dark:text-gray-400 mt-2">{t('reports.descriptionProductInventoryHistory')}</p>
		</a>
		<a href="/reports/expiry" class="card p-6 hover:bg-surface-200 dark:hover:bg-surface-700 transition-colors">
			<h2 class="text-lg font-semibold">{t('reports.expiryWarning')}</h2>
			<p class="text-sm text-gray-500 dark:text-gray-400 mt-2">{t('reports.descriptionExpiryWarning')}</p>
		</a>
	</div>
</div>
{/key}