"use client";

import { useEffect, useId, useRef, useState, type KeyboardEvent } from "react";
import { Alert, Button, Card } from "@/components/ui";
import { errorMessage } from "@/lib/api";
import { isCritical, levelLabels, type TriageLevel, type TriageResult } from "@/lib/cases";

const tones: Record<TriageLevel, string> = {
  normal: "border-success-border bg-success-soft text-success",
  caution: "border-warning-border bg-warning-soft text-warning",
  urgent: "border-danger-border bg-danger-soft text-danger",
  emergency: "border-danger bg-danger text-white",
};

export function LevelBadge({ level }: { level: TriageLevel }) {
  return (
    <span
      className={`inline-flex w-fit items-center rounded-full border px-space-sm py-space-2xs text-caption font-semibold ${tones[level]}`}
    >
      {levelLabels[level]}
    </span>
  );
}

function Guidance({ triage }: { triage: TriageResult }) {
  return (
    <div className="flex flex-col gap-space-md">
      <p className="font-semibold">{triage.drive_advice}</p>
      {triage.safe_stop.length > 0 && (
        <div>
          <h3 className="font-semibold">Güvenli duruş</h3>
          <ol className="mt-space-xs list-decimal space-y-space-2xs pl-space-lg">
            {triage.safe_stop.map((step) => (
              <li key={step}>{step}</li>
            ))}
          </ol>
        </div>
      )}
      <div>
        <h3 className="font-semibold">Profesyonel destek</h3>
        <p>{triage.support}</p>
      </div>
      {triage.emergency_call && (
        <div className="flex flex-col gap-space-xs">
          <p className="font-semibold">{triage.emergency_call}</p>
          <a
            href="tel:112"
            className="inline-flex min-h-12 w-full items-center justify-center rounded-control bg-danger px-space-md py-space-xs text-title text-white hover:opacity-90 sm:w-fit"
          >
            112&apos;yi ara
          </a>
        </div>
      )}
    </div>
  );
}

function Reasons({ triage }: { triage: TriageResult }) {
  if (triage.reasons.length === 0) return null;
  return (
    <div>
      <h3 className="font-semibold">Değerlendirme nedenleri</h3>
      <ul className="mt-space-xs list-disc space-y-space-2xs pl-space-lg">
        {triage.reasons.map((reason) => (
          <li key={reason.rule_id}>{reason.text}</li>
        ))}
      </ul>
    </div>
  );
}

const FOCUSABLE = 'a[href], button:not([disabled]), [tabindex]:not([tabindex="-1"])';

export function CriticalAlert({
  triage,
  onAcknowledge,
}: {
  triage: TriageResult;
  onAcknowledge: () => void;
}) {
  const titleId = useId();
  const descId = useId();
  const ref = useRef<HTMLDivElement>(null);
  const headingRef = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null;
    headingRef.current?.focus();
    const overflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const dialog = ref.current;
    const siblings: HTMLElement[] = [];
    for (let node: HTMLElement | null = dialog; node?.parentElement; node = node.parentElement) {
      for (const sibling of Array.from(node.parentElement.children)) {
        if (sibling !== node && sibling instanceof HTMLElement && !sibling.inert) {
          sibling.inert = true;
          siblings.push(sibling);
        }
      }
      if (node.parentElement === document.body) break;
    }
    return () => {
      document.body.style.overflow = overflow;
      for (const sibling of siblings) sibling.inert = false;
      previous?.focus();
    };
  }, []);

  function trapFocus(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key !== "Tab" || !ref.current) return;
    const items = Array.from(ref.current.querySelectorAll<HTMLElement>(FOCUSABLE));
    const first = items[0];
    const last = items[items.length - 1];
    if (!first || !last) return;
    const active = document.activeElement;
    if (event.shiftKey && (active === first || active === headingRef.current)) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && active === last) {
      event.preventDefault();
      first.focus();
    }
  }

  return (
    <div
      ref={ref}
      role="alertdialog"
      aria-modal="true"
      aria-labelledby={titleId}
      aria-describedby={descId}
      onKeyDown={trapFocus}
      className="fixed inset-0 z-[100] overflow-y-auto bg-danger-soft"
    >
      <div className="mx-auto flex min-h-full max-w-2xl flex-col gap-space-lg px-space-md py-space-lg sm:py-space-2xl">
        <div className="flex flex-col gap-space-sm">
          <LevelBadge level={triage.level} />
          <h2
            id={titleId}
            ref={headingRef}
            tabIndex={-1}
            className="text-heading text-danger outline-none sm:text-display"
          >
            {triage.title}
          </h2>
          <p id={descId}>{triage.message}</p>
        </div>
        <div className="rounded-card border border-danger-border bg-surface p-space-md sm:p-space-lg">
          <Guidance triage={triage} />
        </div>
        <Reasons triage={triage} />
        <div className="mt-auto">
          <Button variant="secondary" onClick={onAcknowledge}>
            Uyarıyı okudum, vakayı göster
          </Button>
        </div>
      </div>
    </div>
  );
}

function FollowUps({
  triage,
  onAnswer,
}: {
  triage: TriageResult;
  onAnswer: (answers: Record<string, string>) => Promise<void>;
}) {
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit() {
    setBusy(true);
    setError(null);
    try {
      await onAnswer(answers);
    } catch (caught) {
      setError(errorMessage(caught));
      setBusy(false);
    }
  }

  return (
    <Card title="Ek sorular">
      <p className="text-ink-muted">
        Daha doğru bir değerlendirme için aşağıdaki soruları yanıtlayın.
      </p>
      {triage.follow_up_questions.map((question) => (
        <fieldset key={question.id} className="flex flex-col gap-space-xs">
          <legend className="mb-space-xs font-semibold">{question.text}</legend>
          {question.options.map((option) => (
            <label
              key={option.id}
              className="flex min-h-11 cursor-pointer items-center gap-space-sm rounded-control border border-surface-border px-space-sm py-space-xs has-checked:border-brand-700 has-checked:bg-brand-50"
            >
              <input
                type="radio"
                name={question.id}
                value={option.id}
                checked={answers[question.id] === option.id}
                onChange={() => setAnswers((prev) => ({ ...prev, [question.id]: option.id }))}
                className="size-4 shrink-0 accent-brand-700"
              />
              {option.label}
            </label>
          ))}
        </fieldset>
      ))}
      {error && (
        <Alert title="Yanıtlar gönderilemedi" tone="error">
          {error}
        </Alert>
      )}
      <Button
        onClick={submit}
        disabled={Object.keys(answers).length === 0}
        state={busy ? "loading" : "idle"}
        stateMessage="Yeniden değerlendiriliyor…"
      >
        Yanıtları gönder
      </Button>
    </Card>
  );
}

export function TriageView({
  triage,
  onAnswer,
}: {
  triage: TriageResult;
  onAnswer?: (answers: Record<string, string>) => Promise<void>;
}) {
  const critical = isCritical(triage.level);
  return (
    <div className="flex flex-col gap-space-md">
      <Card
        title={triage.title}
        className={critical ? "border-danger-border bg-danger-soft" : undefined}
      >
        <LevelBadge level={triage.level} />
        <p>{triage.message}</p>
        <Guidance triage={triage} />
        <Reasons triage={triage} />
        {!critical && triage.safe_checks.length > 0 && (
          <div>
            <h3 className="font-semibold">Yapabileceğiniz güvenli kontroller</h3>
            <ul className="mt-space-xs list-disc space-y-space-2xs pl-space-lg">
              {triage.safe_checks.map((check) => (
                <li key={check}>{check}</li>
              ))}
            </ul>
          </div>
        )}
        <p className="text-caption text-ink-muted">Kural sürümü: {triage.rules_version}</p>
      </Card>
      {!critical && onAnswer && triage.follow_up_questions.length > 0 && (
        <FollowUps key={triage.id} triage={triage} onAnswer={onAnswer} />
      )}
    </div>
  );
}
