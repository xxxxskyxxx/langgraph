"use client";

import { useState } from "react";
import type { CharacterRef } from "@/lib/types";

interface Props {
  references: CharacterRef[];
  onChange: (refs: CharacterRef[]) => void;
}

export function ReferenceUploader({ references, onChange }: Props) {
  const [name, setName] = useState("");
  const [role, setRole] = useState<"character" | "product">("character");
  const [description, setDescription] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function upload() {
    if (!file || !name.trim()) {
      setError("Name and image required.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const fd = new FormData();
      fd.append("name", name.trim());
      fd.append("role", role);
      fd.append("description", description);
      fd.append("file", file);
      const res = await fetch("/api/uploads", { method: "POST", body: fd });
      if (!res.ok) throw new Error(await res.text());
      const ref: CharacterRef = await res.json();
      onChange([...references, ref]);
      setName("");
      setDescription("");
      setFile(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Upload failed");
    } finally {
      setBusy(false);
    }
  }

  function remove(id: string) {
    onChange(references.filter((r) => r.id !== id));
  }

  return (
    <div className="space-y-3 rounded-lg border border-neutral-800 bg-neutral-950 p-4">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-semibold text-neutral-200">캐릭터 / 제품 레퍼런스</h3>
        <span className="text-xs text-neutral-500">{references.length}개 등록됨</span>
      </div>

      {references.length > 0 && (
        <ul className="grid grid-cols-2 gap-2 sm:grid-cols-3">
          {references.map((r) => (
            <li
              key={r.id}
              className="overflow-hidden rounded border border-neutral-800 bg-neutral-900 text-xs"
            >
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={r.image_url} alt={r.name} className="h-24 w-full object-cover" />
              <div className="flex items-start justify-between p-2">
                <div>
                  <div className="font-medium text-neutral-100">{r.name}</div>
                  <div className="text-neutral-500">{r.role}</div>
                </div>
                <button
                  onClick={() => remove(r.id)}
                  className="text-neutral-500 hover:text-accent"
                  aria-label="Remove"
                >
                  ✕
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}

      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="이름 (예: 주인공 민지)"
          className="rounded border border-neutral-800 bg-neutral-900 px-3 py-2 text-sm"
        />
        <select
          value={role}
          onChange={(e) => setRole(e.target.value as "character" | "product")}
          className="rounded border border-neutral-800 bg-neutral-900 px-3 py-2 text-sm"
        >
          <option value="character">캐릭터</option>
          <option value="product">제품</option>
        </select>
      </div>
      <input
        value={description}
        onChange={(e) => setDescription(e.target.value)}
        placeholder="설명 (선택)"
        className="w-full rounded border border-neutral-800 bg-neutral-900 px-3 py-2 text-sm"
      />
      <div className="flex flex-wrap items-center gap-2">
        <input
          type="file"
          accept="image/*"
          onChange={(e) => setFile(e.target.files?.[0] ?? null)}
          className="text-xs text-neutral-300 file:mr-3 file:rounded file:border-0 file:bg-neutral-800 file:px-3 file:py-1 file:text-neutral-200"
        />
        <button
          type="button"
          onClick={upload}
          disabled={busy || !file || !name.trim()}
          className="ml-auto rounded bg-accent px-4 py-2 text-sm font-semibold text-white disabled:cursor-not-allowed disabled:opacity-50"
        >
          {busy ? "업로드중..." : "추가"}
        </button>
      </div>
      {error && <p className="text-xs text-accent">{error}</p>}
    </div>
  );
}
