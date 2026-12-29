// Theme switcher: "system", "light", or "dark".
(() => {
  const STORAGE_KEY = "ipref.theme";
  const darkQuery = window.matchMedia("(prefers-color-scheme: dark)");
  const buttons = () => document.querySelectorAll("[data-theme-value]");

  // Accessing localStorage throws when the browser blocks site data. The theme
  // can still be switched then, but it is not kept across page loads.
  const load = () => {
    try {
      const value = localStorage.getItem(STORAGE_KEY);
      return ["light", "dark"].includes(value) ? value : "system";
    } catch {
      return "system";
    }
  };
  const save = (value) => {
    try {
      localStorage.setItem(STORAGE_KEY, value);
    } catch {}
  };

  let theme = load();

  const apply = () => {
    const systemTheme = darkQuery.matches ? "dark" : "light";
    document.documentElement.dataset.bsTheme = theme === "system" ? systemTheme : theme;
    buttons().forEach((button) => {
      const active = button.dataset.themeValue === theme;
      button.classList.toggle("active", active);
      button.setAttribute("aria-pressed", active);
    });
  };

  // This script runs in <head>, so only <html> can be updated at this point.
  apply();
  darkQuery.addEventListener("change", apply);

  document.addEventListener("DOMContentLoaded", () => {
    buttons().forEach((button) => {
      button.addEventListener("click", () => {
        theme = button.dataset.themeValue;
        save(theme);
        apply();
      });
    });
    apply();
  });
})();
