import type { Config } from 'tailwindcss';
import { skeleton } from '@skeletonlabs/tw-plugin';
import forms from '@tailwindcss/forms';

export default {
	darkMode: 'class',
	content: [
		'./src/**/*.{html,js,svelte,ts}',
		'./node_modules/@skeletonlabs/skeleton/**/*.{html,js,svelte,ts}'
	],
	theme: {
		extend: {
			colors: {
				primary: 'var(--app-primary)',
				'primary-foreground': 'var(--app-panel)',
				secondary: 'var(--app-muted)',
				accent: 'var(--app-primary-strong)',
				background: 'var(--app-bg)',
				foreground: 'var(--app-ink)',
				'panel-muted': 'var(--app-panel-muted)',
				border: 'var(--app-border)',
				destructive: 'var(--app-danger)',
				ring: 'var(--app-primary)'
			},
			spacing: {
				'xs': '4px',
				'sm': '8px',
				'md': '16px',
				'lg': '24px',
				'xl': '32px',
				'2xl': '48px',
				'3xl': '64px'
			},
			boxShadow: {
				'sm': '0 1px 2px rgba(0,0,0,0.05)',
				'md': '0 4px 6px rgba(0,0,0,0.1)',
				'lg': '0 10px 15px rgba(0,0,0,0.1)',
				'xl': '0 20px 25px rgba(0,0,0,0.15)'
			},
			fontFamily: {
				'sans': ['Fira Sans', 'ui-sans-serif', 'system-ui'],
				'mono': ['Fira Code', 'ui-monospace', 'SFMono-Regular']
			}
		}
	},
	plugins: [
		forms,
		skeleton({
			themes: {
				preset: [
					{
						name: 'skeleton',
						enhancements: true
					}
				]
			}
		})
	]
} satisfies Config;
