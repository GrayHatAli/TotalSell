/// <reference types="@sveltejs/kit" />
/// <reference types="vite-plugin-pwa/client" />

declare namespace App {
	interface Locals {
		locale: string;
		dir: 'ltr' | 'rtl';
	}
}
