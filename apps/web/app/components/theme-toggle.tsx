"use client";

import { useEffect, useState } from "react";
import { Icon } from "./ui-icon";

export type Theme = "system" | "light" | "dark";

export function ThemeToggle({ value, onChange }: { value: Theme; onChange: (value: Theme) => void }) {
  const [systemDark, setSystemDark] = useState(false);

  useEffect(() => {
    if (value !== "system") return;
    const preference = window.matchMedia("(prefers-color-scheme: dark)");
    const update = () => setSystemDark(preference.matches);
    update();
    preference.addEventListener("change", update);
    return () => preference.removeEventListener("change", update);
  }, [value]);

  const activeTheme = value === "system" ? (systemDark ? "dark" : "light") : value;
  const nextTheme = activeTheme === "dark" ? "light" : "dark";

  return (
    <button
      className="theme-toggle"
      type="button"
      aria-label={`Switch to ${nextTheme} theme`}
      title={`Switch to ${nextTheme} theme`}
      onClick={() => {
        const activeTheme = value === "system"
          ? (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light")
          : value;
        onChange(activeTheme === "dark" ? "light" : "dark");
      }}
    >
      <Icon name={nextTheme} />
    </button>
  );
}
