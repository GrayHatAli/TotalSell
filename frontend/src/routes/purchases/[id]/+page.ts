// The id is only known at runtime, so this route cannot be prerendered.
// The static server falls back to 200.html and the client router renders it.
export const prerender = false;
