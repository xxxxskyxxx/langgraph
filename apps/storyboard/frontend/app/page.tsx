"use client";

import { useState } from "react";
import { ReferenceUploader } from "@/components/ReferenceUploader";
import { ShotCard } from "@/components/ShotCard";
import type {
  AspectRatio,
  CharacterRef,
  FormatPreset,
  Resolution,
  StoryboardRequestBody,
  StoryboardResponse,
} from "@/lib/types";

const ASPECT_OPTIONS: { value: AspectRatio; label: string }[] = [
  { value: "16:9", label: "16:9 (CF / 영상)" },
  { value: "2.39:1", label: "2.39:1 (영화 시네마스코프)" },
  { value: "9:16", label: "9:16 (숏츠 / 릴스)" },
  { value: "1:1", label: "1:1 (CF 스퀘어)" },
  { value: "4:5", label: "4:5 (인스타 포스트)" },
];

const RESOLUTION_OPTIONS: { value: Resolution; label: string }[] = [
  { value: "1080p", label: "1080p (HD)" },
  { value: "2K", label: "2K (QHD)" },
  { value: "4K", label: "4K (UHD)" },
];

const FORMAT_OPTIONS: { value: FormatPreset; label: string }[] = [
  { value: "cf", label: "CF / 광고" },
  { value: "movie", label: "영화" },
  { value: "shorts", label: "숏츠" },
  { value: "music_video", label: "뮤직비디오" },
];

export default function Page() {
  const [story, setStory] = useState("");
  const [styleNotes, setStyleNotes] = useState("");
  const [aspect, setAspect] = useState<AspectRatio>("16:9");
  const [resolution, setResolution] = useState<Resolution>("2K");
  const [format, setFormat] = useState<FormatPreset>("movie");
  const [shotCount, setShotCount] = useState<number | "">("");
  const [refs, setRefs] = useState<CharacterRef[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<StoryboardResponse | null>(null);

  async function generate() {
    if (!story.trim()) {
      setError("스토리를 입력해주세요.");
      return;
    }
    setBusy(true);
    setError(null);
    setResult(null);

    const body: StoryboardRequestBody = {
      story: story.trim(),
      style_notes: styleNotes.trim() || null,
      aspect_ratio: aspect,
      resolution,
      format_preset: format,
      shot_count: shotCount === "" ? null : Number(shotCount),
      references: refs,
    };

    try {
      const res = await fetch("/api/storyboard", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (!res.ok) {
        const text = await res.text();
        throw new Error(text || res.statusText);
      }
      setResult((await res.json()) as StoryboardResponse);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Generation failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="mx-auto max-w-7xl space-y-8 p-6 sm:p-10">
      <header className="space-y-2">
        <h1 className="text-3xl font-bold tracking-tight">Storyboard Generator</h1>
        <p className="text-sm text-neutral-400">
          스토리 + 캐릭터/제품 이미지 → 일관된 스토리보드 + Higgsfield 이미지 + Kling/Seedance 영상 프롬프트
        </p>
      </header>

      <section className="grid gap-6 lg:grid-cols-2">
        <div className="space-y-3">
          <label className="block text-sm font-semibold text-neutral-200">스토리</label>
          <textarea
            value={story}
            onChange={(e) => setStory(e.target.value)}
            rows={8}
            placeholder="예: 비 오는 새벽 도시. 여주인공이 새 향수를 들고 거리를 걸으며 자신감을 되찾는다..."
            className="w-full rounded-lg border border-neutral-800 bg-neutral-950 p-3 text-sm leading-relaxed"
          />
          <label className="block text-sm font-semibold text-neutral-200">디렉터 노트 (선택)</label>
          <textarea
            value={styleNotes}
            onChange={(e) => setStyleNotes(e.target.value)}
            rows={3}
            placeholder="예: Wong Kar-wai 분위기, 따뜻한 텅스텐 + 네온, 35mm 아나모픽"
            className="w-full rounded-lg border border-neutral-800 bg-neutral-950 p-3 text-sm"
          />
        </div>

        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <Field label="포맷">
              <select
                value={format}
                onChange={(e) => setFormat(e.target.value as FormatPreset)}
                className="select"
              >
                {FORMAT_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </select>
            </Field>
            <Field label="화면비">
              <select
                value={aspect}
                onChange={(e) => setAspect(e.target.value as AspectRatio)}
                className="select"
              >
                {ASPECT_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </select>
            </Field>
            <Field label="해상도">
              <select
                value={resolution}
                onChange={(e) => setResolution(e.target.value as Resolution)}
                className="select"
              >
                {RESOLUTION_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </select>
            </Field>
            <Field label="샷 개수 (선택)">
              <input
                type="number"
                min={1}
                max={30}
                value={shotCount}
                onChange={(e) =>
                  setShotCount(e.target.value === "" ? "" : Number(e.target.value))
                }
                placeholder="자동"
                className="select"
              />
            </Field>
          </div>

          <ReferenceUploader references={refs} onChange={setRefs} />

          <button
            onClick={generate}
            disabled={busy}
            className="w-full rounded-lg bg-accent px-4 py-3 font-semibold text-white shadow-lg transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {busy ? "스토리보드 생성 중... (이미지 렌더링까지 1-3분)" : "스토리보드 생성"}
          </button>
          {error && (
            <p className="rounded border border-accent/40 bg-accent/10 p-3 text-xs text-accent">
              {error}
            </p>
          )}
        </div>
      </section>

      {result && (
        <section className="space-y-4">
          <div className="rounded-lg border border-neutral-800 bg-neutral-950 p-4">
            <p className="text-xs uppercase tracking-wider text-neutral-500">Logline</p>
            <p className="mt-1 text-lg text-neutral-100">{result.logline}</p>
            <p className="mt-2 text-xs text-neutral-500">
              {result.format_preset} · {result.aspect_ratio} · {result.resolution} ·{" "}
              {result.shots.length}개 샷 · project {result.project_id}
            </p>
          </div>

          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {result.shots.map((shot) => (
              <ShotCard key={shot.shot_id} shot={shot} />
            ))}
          </div>
        </section>
      )}

      <style jsx global>{`
        .select {
          width: 100%;
          background: #0a0a0a;
          border: 1px solid #262626;
          border-radius: 0.5rem;
          padding: 0.5rem 0.75rem;
          font-size: 0.875rem;
          color: #fafafa;
        }
      `}</style>
    </main>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="block text-xs font-medium text-neutral-300">
      <span className="mb-1 block">{label}</span>
      {children}
    </label>
  );
}
