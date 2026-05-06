"use client";

import { useState } from "react";
import type { Shot } from "@/lib/types";
import { CopyButton } from "./CopyButton";

const ASPECT_CLASS: Record<string, string> = {
  "1:1": "aspect-square",
  "4:5": "aspect-[4/5]",
  "9:16": "aspect-[9/16]",
  "16:9": "aspect-video",
  "2.39:1": "aspect-[2.39/1]",
};

type Tab = "image" | "kling" | "seedance";

export function ShotCard({ shot }: { shot: Shot }) {
  const [tab, setTab] = useState<Tab>("image");
  const aspectClass = ASPECT_CLASS[shot.image_prompt.aspect_ratio] ?? "aspect-video";

  const imageJson = JSON.stringify(shot.image_prompt, null, 2);
  const klingJson = JSON.stringify(shot.kling_prompt, null, 2);
  const seedanceJson = JSON.stringify(shot.seedance_prompt, null, 2);
  const active =
    tab === "image" ? imageJson : tab === "kling" ? klingJson : seedanceJson;

  return (
    <article className="overflow-hidden rounded-xl border border-neutral-800 bg-neutral-950">
      <header className="flex items-center justify-between border-b border-neutral-800 px-4 py-3">
        <div>
          <span className="font-mono text-xs text-neutral-500">{shot.shot_id}</span>
          <h3 className="text-base font-semibold text-neutral-100">{shot.title}</h3>
          <p className="text-xs text-neutral-500">{shot.beat}</p>
        </div>
        <span className="rounded bg-neutral-900 px-2 py-1 font-mono text-xs text-neutral-400">
          {shot.duration_seconds.toFixed(1)}s
        </span>
      </header>

      <div className={`relative w-full overflow-hidden bg-neutral-900 ${aspectClass}`}>
        {shot.image_url ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={shot.image_url} alt={shot.title} className="h-full w-full object-cover" />
        ) : (
          <div className="flex h-full w-full items-center justify-center text-xs text-neutral-500">
            {shot.image_error ? `Render failed: ${shot.image_error}` : "이미지 생성 중..."}
          </div>
        )}
      </div>

      <div className="grid grid-cols-3 gap-1 border-b border-neutral-800 bg-neutral-900 p-1 text-xs">
        {(["image", "kling", "seedance"] as Tab[]).map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={`rounded px-2 py-1 transition ${
              tab === t
                ? "bg-accent text-white"
                : "text-neutral-400 hover:bg-neutral-800 hover:text-neutral-200"
            }`}
          >
            {t === "image" ? "Image JSON" : t === "kling" ? "Kling AI" : "Seedance 2"}
          </button>
        ))}
      </div>

      <div className="space-y-2 p-3">
        <div className="flex justify-end">
          <CopyButton value={active} label="Copy JSON" />
        </div>
        <pre className="max-h-72 overflow-auto rounded bg-black/60 p-3 font-mono text-[11px] leading-relaxed text-neutral-200">
          {active}
        </pre>

        <details className="text-xs text-neutral-400">
          <summary className="cursor-pointer text-neutral-300">샷 메타</summary>
          <ul className="mt-2 space-y-1 pl-4">
            <li>📷 {shot.image_prompt.camera.type} • {shot.image_prompt.camera.lens}</li>
            <li>🎬 {shot.image_prompt.camera.shot_size} • {shot.image_prompt.camera.angle}</li>
            <li>🎥 {shot.image_prompt.camera.movement}</li>
            <li>💡 {shot.image_prompt.lighting.setup} ({shot.image_prompt.lighting.color_temperature})</li>
            <li>🎨 {shot.image_prompt.color_palette.join(" / ")}</li>
            <li>🌫️ {shot.image_prompt.atmosphere}</li>
          </ul>
        </details>
      </div>
    </article>
  );
}
