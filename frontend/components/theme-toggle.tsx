"use client";

import { useLayoutEffect, useSyncExternalStore } from "react";
import { MoonIcon, SunIcon } from "@/components/icons";
import { applyTheme, THEME_KEY, type ThemeName } from "@/lib/theme";

function subscribe(onChange: () => void) {
  window.addEventListener("atrium-theme", onChange);
  return () => window.removeEventListener("atrium-theme", onChange);
}

function themeSnapshot(): ThemeName {
  return localStorage.getItem(THEME_KEY) === "light" ? "light" : "dark";
}

export function ThemeSync() {
  useLayoutEffect(() => {
    applyTheme(themeSnapshot());
  }, []);
  return null;
}

export function ThemeToggle() {
  const theme = useSyncExternalStore(subscribe, themeSnapshot, () => "dark" as const);
  const next: ThemeName = theme === "dark" ? "light" : "dark";

  return (
    <button
      type="button"
      aria-label={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
      onClick={() => {
        applyTheme(next);
        window.dispatchEvent(new Event("atrium-theme"));
      }}
      className="flex h-8 w-8 items-center justify-center rounded-full text-muted hover:bg-wash hover:text-ink"
    >
      {theme === "dark" ? <SunIcon /> : <MoonIcon />}
    </button>
  );
}
