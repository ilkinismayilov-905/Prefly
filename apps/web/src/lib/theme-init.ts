// Kept apart from theme.ts: the root layout (a server component) imports it, and theme.ts uses a hook.
export const THEME_KEY = "prefly.theme";

/**
 * Runs in <head> before the first paint (no flash of the wrong theme): the same rule as
 * storedTheme + applyTheme, as a string because it executes before React.
 */
export const THEME_INIT_SCRIPT = `try{var t=localStorage.getItem(${JSON.stringify(THEME_KEY)});if(t==="light"||t==="dark")document.documentElement.dataset.theme=t}catch(e){}`;
