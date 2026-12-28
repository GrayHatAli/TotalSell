// Display-only calendar for date pickers: storage, filters sent to the API and
// the database stay Gregorian. These are the Jalaali conversion routines, kept
// local so the frontend needs no date library.
const div = (a: number, b: number) => Math.trunc(a / b);
const mod = (a: number, b: number) => a - Math.trunc(a / b) * b;

const BREAKS = [
	-61, 9, 38, 199, 426, 686, 756, 818, 1111, 1181, 1210, 1635, 2060, 2097, 2192, 2262, 2324, 2394,
	2456, 3178
];

function jalCal(jy: number): { leap: number; gy: number; march: number } {
	const gy = jy + 621;
	let leapJ = -14;
	let jp = BREAKS[0];
	let jump = 0;
	let jm = 0;
	let i = 1;
	for (; i < BREAKS.length; i += 1) {
		jm = BREAKS[i];
		jump = jm - jp;
		if (jy < jm) break;
		leapJ = leapJ + div(jump, 33) * 8 + div(mod(jump, 33), 4);
		jp = jm;
	}
	let n = jy - jp;
	leapJ = leapJ + div(n, 33) * 8 + div(mod(n, 33) + 3, 4);
	if (mod(jump, 33) === 4 && jump - n === 4) leapJ += 1;
	const leapG = div(gy, 4) - div((div(gy, 100) + 1) * 3, 4) - 150;
	const march = 20 + leapJ - leapG;
	if (jump - n < 6) n = n - jump + div(jump + 4, 33) * 33;
	let leap = mod(mod(n + 1, 33) - 1, 4);
	if (leap === -1) leap = 4;
	return { leap, gy, march };
}

function g2d(gy: number, gm: number, gd: number): number {
	let d =
		div((gy + div(gm - 8, 6) + 100100) * 1461, 4) + div(153 * mod(gm + 9, 12) + 2, 5) + gd - 34840408;
	d = d - div(div(gy + 100100 + div(gm - 8, 6), 100) * 3, 4) + 752;
	return d;
}

function d2g(jdn: number): [number, number, number] {
	let j = 4 * jdn + 139361631;
	j = j + div(div(4 * jdn + 183187720, 146097) * 3, 4) * 4 - 3908;
	const i = div(mod(j, 1461), 4) * 5 + 308;
	const gd = div(mod(i, 153), 5) + 1;
	const gm = mod(div(i, 153), 12) + 1;
	const gy = div(j, 1461) - 100100 + div(8 - gm, 6);
	return [gy, gm, gd];
}

function j2d(jy: number, jm: number, jd: number): number {
	const r = jalCal(jy);
	return g2d(r.gy, 3, r.march) + (jm - 1) * 31 - div(jm, 7) * (jm - 7) + jd - 1;
}

function d2j(jdn: number): [number, number, number] {
	const gy = d2g(jdn)[0];
	let jy = gy - 621;
	const r = jalCal(jy);
	let k = jdn - g2d(gy, 3, r.march);
	if (k >= 0) {
		if (k <= 185) return [jy, 1 + div(k, 31), mod(k, 31) + 1];
		k -= 186;
	} else {
		jy -= 1;
		k += 179;
		if (r.leap === 1) k += 1;
	}
	return [jy, 7 + div(k, 30), mod(k, 30) + 1];
}

const pad = (n: number) => String(n).padStart(2, '0');

function latinDigits(text: string): string {
	return text
		.replace(/[\u06F0-\u06F9]/g, (c) => String(c.charCodeAt(0) - 0x06f0))
		.replace(/[\u0660-\u0669]/g, (c) => String(c.charCodeAt(0) - 0x0660));
}

/** Gregorian `YYYY-MM-DD` to Solar Hijri `YYYY/MM/DD`. Empty when unparsable. */
export function toJalali(iso: string | null | undefined): string {
	const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec((iso ?? '').trim());
	if (!match) return '';
	const [jy, jm, jd] = d2j(g2d(Number(match[1]), Number(match[2]), Number(match[3])));
	return `${jy}/${pad(jm)}/${pad(jd)}`;
}

/** Number of days in a Solar Hijri month (month 12 is 30 in leap years). */
export function jalaliMonthLength(jy: number, jm: number): number {
	if (jm <= 6) return 31;
	if (jm <= 11) return 30;
	return jalCal(jy).leap === 0 ? 30 : 29;
}

/** Solar Hijri `YYYY/MM/DD` (or `YYYY-MM-DD`, Persian digits too) to Gregorian. */
export function toGregorian(jalali: string | null | undefined): string | null {
	const text = latinDigits((jalali ?? '').trim()).replace(/[-.]/g, '/');
	const match = /^(\d{4})\/(\d{1,2})\/(\d{1,2})$/.exec(text);
	if (!match) return null;
	const jy = Number(match[1]);
	const jm = Number(match[2]);
	const jd = Number(match[3]);
	if (jy < 1200 || jy > 1700 || jm < 1 || jm > 12 || jd < 1 || jd > 31) return null;
	const [gy, gm, gd] = d2g(j2d(jy, jm, jd));
	// A day such as 31 in a 30-day month must not roll over into the next month.
	const back = d2j(g2d(gy, gm, gd));
	if (back[0] !== jy || back[1] !== jm || back[2] !== jd) return null;
	return `${gy}-${pad(gm)}-${pad(gd)}`;
}
