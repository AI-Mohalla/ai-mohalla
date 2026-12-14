"use client";

import { useEffect, useRef, useState } from "react";
import { Icon } from "./ui-icon";
export type Theme = "system" | "light" | "dark";
const options: { value: Theme; label: string; description: string }[] = [
  { value: "system", label: "System", description: "Follow device setting" },
  { value: "light", label: "Light", description: "Mineral alabaster" },
  { value: "dark", label: "Dark", description: "Obsidian pine" },
];

export function ThemePicker({ value, onChange }: { value: Theme; onChange: (value: Theme) => void }) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const optionButtons = useRef<(HTMLButtonElement | null)[]>([]);
  useEffect(() => {
    if (!open) return;
    optionButtons.current[options.findIndex(option => option.value === value)]?.focus();
    function dismiss(event: PointerEvent) {
      if (!root.current?.contains(event.target as Node)) setOpen(false);
    }
    document.addEventListener("pointerdown", dismiss);
    return () => document.removeEventListener("pointerdown", dismiss);
  }, [open, value]);
  return <div className="theme-picker" ref={root} onBlur={event => {
    if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false);
  }} onKeyDown={event => {
    if (event.key === "Escape") { event.preventDefault(); setOpen(false); trigger.current?.focus(); }
    if (!open) return;
    const index = optionButtons.current.indexOf(document.activeElement as HTMLButtonElement);
    const next = event.key === "ArrowDown" ? (index + 1) % 3 : event.key === "ArrowUp" ? (index + 2) % 3 : event.key === "Home" ? 0 : event.key === "End" ? 2 : -1;
    if (next >= 0) { event.preventDefault(); optionButtons.current[next]?.focus(); }
  }}>
    <button ref={trigger} className="theme-trigger" type="button" aria-label={`Color theme: ${value}. Change appearance`} aria-expanded={open} aria-controls="theme-options" onClick={() => setOpen(!open)}><Icon name={value} /><span>{options.find(option => option.value === value)?.label}</span><Icon name="chevron" className="theme-chevron" /></button>
    {open && <div className="theme-popover" id="theme-options" role="group" aria-label="Color theme"><span className="theme-title">Appearance</span>{options.map((option, index) => <button ref={element => { optionButtons.current[index] = element; }} key={option.value} className="theme-option" type="button" aria-pressed={value === option.value} onClick={() => { onChange(option.value); setOpen(false); trigger.current?.focus(); }}><Icon name={option.value} /><span><strong>{option.label}</strong><small>{option.description}</small></span>{value === option.value && <Icon name="check" className="theme-check" />}</button>)}</div>}
  </div>;
}
