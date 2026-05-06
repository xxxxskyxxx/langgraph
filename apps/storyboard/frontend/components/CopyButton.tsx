"use client";

import { useState } from "react";

export function CopyButton({ value, label = "Copy" }: { value: string; label?: string }) {
  const [copied, setCopied] = useState(false);

  return (
    <button
      type="button"
      onClick={async () => {
        await navigator.clipboard.writeText(value);
        setCopied(true);
        setTimeout(() => setCopied(false), 1500);
      }}
      className="rounded border border-neutral-700 bg-neutral-900 px-2 py-1 text-xs text-neutral-300 transition hover:border-accent hover:text-white"
    >
      {copied ? "Copied!" : label}
    </button>
  );
}
