<script lang="ts">
	import '../app.css';
	import { onMount } from 'svelte';
	import { page } from '$app/state';
	import { goto } from '$app/navigation';
	import { currentUser, isAuthenticated } from '#lib/stores/auth';
	import { businessProfile, hasStoreName, loadBusinessProfile } from '#lib/stores/businessProfile';
	import { locale, dir, setLocale, t } from '#lib/i18n';
	import { fetchMe, logoutRequest } from '#lib/api/auth';
	import { apiLogout, getRefreshToken } from '#lib/api/client';
	import { browser } from '$app/env';
	import ToastContainer from '#lib/components/ToastContainer.svelte';
	import { online } from '#lib/stores/online';
	import { registerSW } from 'virtual:pwa-register';
	interface Props {
		children?: import('svelte').Snippet;
	}

	let { children }: Props = $props();

	let sidebarOpen = $state(false);
	let userMenuOpen = $state(false);
	let profileReady = $state(false);
	let profileLoadStarted = $state(false);
	let profileLoadFailed = $state(false);
	let userLoadStarted = $state(false);
	let localeReady = $state(false);
	let localeChosen = $state(false);


	onMount(async () => {
		registerSW({ immediate: true });
		const saved = localStorage.getItem('locale');
		if (saved === 'en' || saved === 'fa') {
			setLocale(saved);
			localeChosen = true;
		}
		localeReady = true;

		if ($isAuthenticated) {
			userLoadStarted = true;
			try {
				const user = await fetchMe();
				$currentUser = user;
			} catch {
				$isAuthenticated = false;
				if (page.url.pathname !== '/login') {
					goto('/login');
				}
			}
		}
	});


	function chooseLocale(next: 'en' | 'fa') {
		setLocale(next);
		localStorage.setItem('locale', next);
		localeChosen = true;
		if (!$isAuthenticated) {
			goto('/login');
		}
	}


	function startProfileLoad() {
		profileLoadFailed = false;
		// loadBusinessProfile returns null only on failure; GET always returns an object.
		loadBusinessProfile().then((profile) => {
			profileLoadFailed = profile === null;
			profileReady = true;
		});
	}





	function toggleSidebar() {
		sidebarOpen = !sidebarOpen;
	}

	async function handleLogout() {
		const refreshToken = getRefreshToken();
		if (refreshToken) {
			try {
				await logoutRequest(refreshToken);
			} catch {
				// ignore
			}
		}
		apiLogout();
		$currentUser = null;
		$isAuthenticated = false;
		businessProfile.set(null);
		profileReady = false;
		profileLoadStarted = false;
		profileLoadFailed = false;
		userLoadStarted = false;
		userMenuOpen = false;
		goto('/login');
	}

	const navItems = [
		{ label: 'nav.dashboard', href: '/dashboard', icon: 'M4 13h6V4H4v9Zm10 7h6V4h-6v16ZM4 20h6v-5H4v5Z' },
		{ label: 'nav.sales', href: '/sales', icon: 'M3 3v18h18M8 16v-5m4 5V8m4 8v-3' },
		{ label: 'nav.purchases', href: '/purchases', icon: 'M6 7V6a6 6 0 1 1 12 0v1h2.2l1 14H2.8l1-14H6Zm2 0h8V6a4 4 0 0 0-8 0v1Z' },
		{ label: 'nav.payments', href: '/payments', icon: 'M2 7a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V7Zm0 3h20' },
		{ label: 'nav.customers', href: '/customers', icon: 'M16 11a4 4 0 1 0-8 0 4 4 0 0 0 8 0ZM4 20a8 8 0 0 1 16 0H4Z' },
		{ label: 'nav.suppliers', href: '/suppliers', icon: 'M3 20h18V9l-5 3V9l-5 3V4H3v16Zm4-4h3v2H7v-2Zm6 0h3v2h-3v-2Z' },
		{ label: 'nav.products', href: '/products', icon: 'M12 3 3.5 7.5 12 12l8.5-4.5L12 3Zm-8 7v7l8 4 8-4v-7l-8 4-8-4Z' },
		{ label: 'nav.categories', href: '/categories', icon: 'M4 5h7v6H4V5Zm9 0h7v6h-7V5ZM4 13h7v6H4v-6Zm9 0h7v6h-7v-6Z' },
		{ label: 'nav.tags', href: '/tags', icon: 'M4 5v6.5L12.5 20 20 12.5 11.5 4H5' },
		{ label: 'nav.inventory', href: '/inventory', icon: 'M16.5 9.4 7.55 4.24M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z' },
		{ label: 'nav.bankAccounts', href: '/bank-accounts', icon: 'M3 10l9-6 9 6M5 10v8m4-8v8m6-8v8m4-8v8M3 20h18' },
		{ label: 'nav.accounting', href: '/accounting/journal-entries', icon: 'M4 19.5A2.5 2.5 0 0 1 6.5 17H20M4 19.5A2.5 2.5 0 0 1 6.5 22H20V2H6.5A2.5 2.5 0 0 0 4 4.5v15Z' },
		{ label: 'nav.reports', href: '/reports', icon: 'M3 3v18h18M7 15l4-4 3 3 5-6' },
		{ label: 'nav.settings', href: '/settings', icon: 'M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm7.4-3a7.4 7.4 0 0 0-.1-1.2l2.1-1.6-2-3.4-2.4 1a7.6 7.6 0 0 0-2-1.2L14.6 3h-4l-.4 2.6a7.6 7.6 0 0 0-2 1.2l-2.4-1-2 3.4 2.1 1.6a7.4 7.4 0 0 0 0 2.4L3.8 14.8l2 3.4 2.4-1a7.6 7.6 0 0 0 2 1.2l.4 2.6h4l.4-2.6a7.6 7.6 0 0 0 2-1.2l2.4 1 2-3.4-2.1-1.6c.1-.4.1-.8.1-1.2Z' }
	];
	let isLoginPage = $derived(page.url.pathname === '/login');
	let isOnboardingPage = $derived(page.url.pathname === '/onboarding');
	let activeNav = $derived(navItems.find((item) => page.url.pathname.startsWith(item.href)));
	$effect.pre(() => {
		if (typeof document !== 'undefined') {
			document.documentElement.dir = $dir;
			document.documentElement.lang = $locale;
		}
	});
	// After login the layout stays mounted, so onMount does not run again. Load the
	// user here too; the admin store-setup gate depends on the admin flag.
	$effect.pre(() => {
		if (browser && $isAuthenticated && !$currentUser && !userLoadStarted) {
			userLoadStarted = true;
			fetchMe()
				.then((user) => {
					$currentUser = user;
				})
				.catch(() => {
					$isAuthenticated = false;
					goto('/login');
				});
		}
	});
	$effect.pre(() => {
		if (browser && localeReady && localeChosen && !$isAuthenticated && page.url.pathname !== '/login') {
			goto('/login');
		}
	});
	// Load the store profile once per login so the setup gate and the sidebar can use it.
	$effect.pre(() => {
		if (browser && $isAuthenticated && !profileLoadStarted) {
			profileLoadStarted = true;
			startProfileLoad();
		}
	});
	// Only an admin sets the store name. A failed load must not look like an empty store name.
	let needsStoreSetup =
		$derived(browser &&
		$isAuthenticated &&
		$currentUser?.is_admin &&
		profileReady &&
		!profileLoadFailed &&
		!hasStoreName($businessProfile));
	// First login without a store name: keep the user on the setup page.
	$effect.pre(() => {
		if (needsStoreSetup && page.url.pathname !== '/onboarding') {
			goto('/onboarding');
		}
	});
	// Setup is done: leave the setup page.
	$effect.pre(() => {
		if (browser && $isAuthenticated && profileReady && hasStoreName($businessProfile) && isOnboardingPage) {
			goto('/dashboard');
		}
	});
</script>

{#if browser && localeReady && !localeChosen}
	<div class="min-h-screen flex items-center justify-center px-4">
		<div class="card w-full max-w-md space-y-6 p-8 text-center">
			<div class="space-y-2">
				<h1 class="text-2xl font-black">{t('language.choose')}</h1>
				<p class="text-sm text-muted">{t('language.subtitle')}</p>
			</div>
			<div class="grid grid-cols-2 gap-3">
				<button type="button" class="btn btn-primary !min-h-12 text-base" onclick={() => chooseLocale('fa')}>{t('language.persian')}</button>
				<button type="button" class="btn !min-h-12 text-base" onclick={() => chooseLocale('en')}>{t('language.english')}</button>
			</div>
		</div>
	</div>
{:else if isLoginPage || isOnboardingPage}
	{@render children?.()}
{:else if browser && $isAuthenticated && profileLoadFailed}
	<div class="grid min-h-screen place-items-center p-4">
		<div class="card p-6 space-y-4 text-center">
			<p class="font-medium">{t('common.loadFailed')}</p>
			<button class="btn btn-primary" type="button" onclick={startProfileLoad}>{t('common.retry')}</button>
		</div>
	</div>
{:else if browser && $isAuthenticated && (!profileReady || needsStoreSetup)}
	<div class="grid min-h-screen place-items-center text-sm text-muted">{t('common.loading')}</div>
{:else}
<div class="app-shell flex h-screen overflow-hidden">
	<!-- NOTE: no flex-row-reverse here. CSS flex `row` already starts from the
	     right when the document is dir=rtl, so the sidebar (first child) sticks
	     to the right edge in Persian and the left edge in English. -->
	<!-- Mobile overlay -->
	{#if sidebarOpen}
		<button
			type="button"
			class="fixed inset-0 z-40 bg-black/50 lg:hidden"
			aria-label={t('common.closeNav')}
			onclick={toggleSidebar}
		></button>
	{/if}

	<!-- Sidebar -->
	{#key $locale}
	<aside
		class="app-sidebar fixed lg:static inset-y-0 start-0 z-50 w-72 border-e transform transition-transform duration-200 ease-in-out
			{sidebarOpen ? 'translate-x-0' : ($dir === 'rtl' ? 'translate-x-full' : '-translate-x-full')}
			lg:translate-x-0 lg:relative overflow-y-auto"
	>
		<div class="p-5 border-b" style="border-color: var(--app-border);">
			<div class="flex items-center gap-3">
				<div class="grid h-11 w-11 place-items-center rounded-xl bg-emerald-600 text-lg font-black text-white shadow-sm">
					{($businessProfile?.store_name?.trim() || 'T').charAt(0).toUpperCase()}
				</div>
				<div class="min-w-0">
					<p class="truncate text-base font-black tracking-tight">{$businessProfile?.store_name?.trim() || t('app.name')}</p>
					<p class="text-[11px] font-semibold uppercase tracking-wider text-muted">{t('app.tagline')}</p>
				</div>
			</div>
		</div>

		<nav class="p-3 space-y-1.5">
			{#each navItems as item}
				<a
					href={item.href}
					class="nav-link {page.url.pathname.startsWith(item.href) ? 'nav-link-active' : ''}"
					onclick={() => { sidebarOpen = false; }}
				>
					<span class="nav-icon" aria-hidden="true">
						<svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24">
							<path stroke-linecap="round" stroke-linejoin="round" d={item.icon} />
						</svg>
					</span>
					<span>{t(item.label)}</span>
				</a>
			{/each}
		</nav>

	</aside>
	{/key}

	<!-- Main content -->
	<div class="flex-1 flex flex-col min-w-0">
		<!-- Top bar -->
		<header class="app-topbar sticky top-0 z-30 flex items-center justify-between gap-4 border-b px-4 py-3 lg:px-6">
			<div class="flex min-w-0 items-center gap-3">
				<button
					onclick={toggleSidebar}
					class="btn btn-ghost lg:hidden !min-h-10 !w-10 !p-0"
					aria-label={t('common.toggleNav')}
				>
					<svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
						<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 6h16M4 12h16M4 18h16" />
					</svg>
				</button>
				{#key $locale}
					<div class="min-w-0">
						<p class="truncate text-base font-bold tracking-tight">{activeNav ? t(activeNav.label) : t('app.name')}</p>
						<p class="truncate text-[11px] font-semibold uppercase tracking-wider text-muted">{$businessProfile?.store_name?.trim() || t('app.name')}</p>
					</div>
				{/key}
			</div>

			{#if $isAuthenticated}
				<div class="relative flex items-center gap-2">
					<button
						onclick={() => { userMenuOpen = !userMenuOpen; }}
						class="btn"
					>
						<div class="flex h-8 w-8 items-center justify-center rounded-md bg-teal-700 text-sm font-black text-white">
							{$currentUser?.email?.charAt(0).toUpperCase() || 'A'}
						</div>
						<span class="hidden max-w-48 truncate text-sm sm:block">{$currentUser?.email || ''}</span>
					</button>

					{#if userMenuOpen}
						{#key $locale}
						<button
							type="button"
							class="fixed inset-0 z-10"
							aria-label={t('common.closeMenu')}
							onclick={() => { userMenuOpen = false; }}
						></button>
						<div class="user-menu absolute end-0 top-full z-20 mt-2 w-56">
							<a
								href="/settings#account"
								onclick={() => { userMenuOpen = false; }}
								class="block w-full border-b px-4 py-3 text-start text-sm font-bold transition-colors hover:bg-teal-50 hover:text-teal-700 dark:hover:bg-teal-950/40"
								style="border-color: var(--app-border);"
							>
								{t('settings.account')}
							</a>
							<button
								onclick={handleLogout}
								class="w-full px-4 py-3 text-start text-sm font-bold transition-colors hover:bg-rose-50 hover:text-rose-700 dark:hover:bg-rose-950/40"
							>
								{t('auth.logout')}
							</button>
						</div>
						{/key}
					{/if}
				</div>
			{/if}
		</header>

		{#if !$online}
			<p role="status" class="border-b border-amber-300 bg-amber-50 px-4 py-2 text-sm font-semibold text-amber-900 lg:px-6">
				{t('app.offline')}
			</p>
		{/if}

		<!-- Page content -->
		<main class="app-main flex-1 overflow-y-auto p-4 sm:p-6 lg:p-8">
			{#key $locale}
				{@render children?.()}
			{/key}
		</main>
	</div>
</div>
{/if}

<ToastContainer />
