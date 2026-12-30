"use client";

import { useState, type ChangeEvent } from "react";
import { Button, Input } from "@/components/ui";
import { formatBytes, validateFile, type SymptomCatalog } from "@/lib/cases";

export const CONSENT_TEXT =
  "Bu dosyaların vakamla birlikte saklanmasına ve vakayı incelemeye yetkili kişilerce görüntülenmesine onay veriyorum.";

export function AttachmentPicker({
  catalog,
  files,
  onChange,
  consent,
  onConsentChange,
  limit = 10,
}: {
  catalog: SymptomCatalog;
  files: File[];
  onChange: (files: File[]) => void;
  consent: boolean;
  onConsentChange: (value: boolean) => void;
  limit?: number;
}) {
  const [error, setError] = useState<string | null>(null);

  function pick(event: ChangeEvent<HTMLInputElement>) {
    const picked = Array.from(event.target.files ?? []);
    event.target.value = "";
    const accepted: File[] = [];
    const problems: string[] = [];
    for (const file of picked) {
      const problem = validateFile(file, catalog);
      if (problem) problems.push(`${file.name}: ${problem}`);
      else if (files.length + accepted.length >= limit) {
        problems.push(`En fazla ${limit} dosya eklenebilir.`);
        break;
      } else accepted.push(file);
    }
    setError(problems.length ? problems.join(" ") : null);
    if (accepted.length) onChange([...files, ...accepted]);
  }

  return (
    <div className="flex flex-col gap-space-sm">
      <Input
        label="Fotoğraf veya ses dosyası"
        type="file"
        multiple
        accept={catalog.attachment_extensions.map((ext) => `.${ext}`).join(",")}
        hint={`JPEG, PNG, WebP veya ses kaydı; dosya başına en fazla ${formatBytes(catalog.attachment_max_bytes)}.`}
        onChange={pick}
        state={error ? "error" : "idle"}
        stateMessage={error ?? undefined}
      />
      {files.length === 0 ? (
        <p className="text-caption text-ink-muted">Henüz dosya seçilmedi.</p>
      ) : (
        <>
          <ul className="flex flex-col gap-space-xs">
            {files.map((file, index) => (
              <li
                key={`${file.name}-${index}`}
                className="flex items-center justify-between gap-space-sm rounded-control border border-surface-border px-space-sm py-space-2xs"
              >
                <span className="min-w-0 truncate text-caption">
                  {file.name} · {formatBytes(file.size)}
                </span>
                <Button
                  variant="ghost"
                  aria-label={`${file.name} dosyasını kaldır`}
                  onClick={() => onChange(files.filter((_, i) => i !== index))}
                >
                  Kaldır
                </Button>
              </li>
            ))}
          </ul>
          <label className="flex min-h-11 cursor-pointer items-start gap-space-sm">
            <input
              type="checkbox"
              checked={consent}
              onChange={(event) => onConsentChange(event.target.checked)}
              className="mt-1 size-4 shrink-0 accent-brand-500"
            />
            <span className="text-caption">{CONSENT_TEXT}</span>
          </label>
        </>
      )}
    </div>
  );
}
