"use client";

import { useState, type FormEvent } from "react";
import { ChronicBadge } from "@/components/chronic";
import {
  Alert,
  Badge,
  Button,
  Card,
  cn,
  Input,
  Modal,
  Textarea,
  type BadgeTone,
} from "@/components/ui";
import { errorMessage } from "@/lib/api";
import {
  caseApi,
  confidenceLabels,
  isCritical,
  parseFaultCodes,
  sourceTypeLabels,
  type ConfidenceBand,
  type DiagnosticCase,
  type Evaluation,
  type FollowUpQuestion,
  type PossibleCause,
} from "@/lib/cases";

const MAX_ANSWERS = 12;

const bandTones: Record<ConfidenceBand, BadgeTone> = {
  low: "neutral",
  medium: "info",
  high: "success",
};
const bands: ConfidenceBand[] = ["low", "medium", "high"];

/** Shows the band only; the engine does not produce a probability. */
function ConfidenceBadge({ band }: { band: ConfidenceBand }) {
  return (
    <Badge tone={bandTones[band]}>
      <span aria-hidden="true" className="flex items-end gap-0.5">
        {bands.map((item, index) => (
          <span
            key={item}
            className={cn(
              "w-1 rounded-sm bg-current",
              ["h-1.5", "h-2.5", "h-3.5"][index],
              index > bands.indexOf(band) && "opacity-25",
            )}
          />
        ))}
      </span>
      Güven: {confidenceLabels[band]}
    </Badge>
  );
}

const formatDay = (value: string) =>
  new Date(value).toLocaleDateString("tr-TR", { dateStyle: "medium", timeZone: "UTC" });

const safeUrl = (value: string | null) => (value && /^https?:\/\//i.test(value) ? value : null);

export function handoffSummary(
  item: DiagnosticCase,
  vehicle: string,
  evaluation: Evaluation,
  causes: PossibleCause[],
  faultCodes: string[],
): string {
  const lines = ["Vaka özeti", `Araç: ${vehicle}`];
  if (item.mileage_km !== null) lines.push(`Kilometre: ${item.mileage_km.toLocaleString("tr-TR")}`);
  if (item.symptoms.length) {
    lines.push(`Belirtiler: ${item.symptoms.map((s) => s.label).join(", ")}`);
  }
  if (item.description) lines.push(`Açıklama: ${item.description}`);
  if (faultCodes.length) lines.push(`Arıza kodları: ${faultCodes.join(", ")}`);
  for (const cause of causes) {
    lines.push(
      "",
      `Olası neden: ${cause.title} (güven: ${confidenceLabels[cause.confidence_band]})`,
      `Eşleşme: ${cause.why_matched.map((r) => r.text).join("; ")}`,
      `Kaynak: ${cause.sources.map((s) => s.source_name).join(", ")}`,
    );
    if (cause.professional_actions.length) {
      lines.push(`Uzman adımları: ${cause.professional_actions.join("; ")}`);
    }
  }
  lines.push(
    "",
    evaluation.disclaimer,
    `Motor: ${evaluation.engine_version} · Bilgi tabanı: ${evaluation.kb_version ?? "yok"}`,
  );
  return lines.join("\n");
}

function List({ title, items }: { title: string; items: string[] }) {
  if (items.length === 0) return null;
  return (
    <div>
      <h4 className="font-semibold">{title}</h4>
      <ul className="mt-space-2xs list-disc space-y-space-2xs pl-space-lg">
        {items.map((text, index) => (
          <li key={`${index}-${text}`}>{text}</li>
        ))}
      </ul>
    </div>
  );
}

export function SuggestionCard({
  cause,
  seenBefore = false,
  onHandoff,
}: {
  cause: PossibleCause;
  /** The vehicle history already contains this fault. */
  seenBefore?: boolean;
  onHandoff?: (cause: PossibleCause) => void;
}) {
  return (
    <article className="flex min-w-0 flex-col gap-space-sm rounded-card border border-surface-border bg-surface-muted p-space-md break-words">
      <div className="flex flex-col gap-space-xs sm:flex-row sm:items-start sm:justify-between">
        <h3 className="font-semibold">
          {cause.rank}. {cause.title}
        </h3>
        <ConfidenceBadge band={cause.confidence_band} />
      </div>
      {seenBefore && <ChronicBadge />}
      {cause.is_synthetic && (
        <p className="text-caption font-semibold text-warning">
          Sentetik test kaydı — gerçek araç bilgisi değildir.
        </p>
      )}
      <p>{cause.description}</p>
      <p className="text-caption text-ink-muted">{cause.explanation}</p>
      <List title="Neden eşleşti?" items={cause.why_matched.map((r) => r.text)} />
      <List title="Uyuşmayan noktalar" items={cause.caveats.map((r) => r.text)} />
      <div className="rounded-control border border-surface-border bg-surface p-space-sm">
        <h4 className="font-semibold">Kaynak</h4>
        <ul className="mt-space-2xs flex flex-col gap-space-2xs">
          {cause.sources.map((source) => {
            const url = safeUrl(source.source_url);
            return (
              <li key={source.id}>
                {url ? (
                  <a
                    href={url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-brand-300 underline"
                  >
                    {source.source_name}
                  </a>
                ) : (
                  source.source_name
                )}{" "}
                <span className="text-caption text-ink-muted">
                  · {sourceTypeLabels[source.source_type] ?? source.source_type} ·{" "}
                  {formatDay(source.published_at)}
                  {source.document_reference && ` · ${source.document_reference}`}
                </span>
              </li>
            );
          })}
        </ul>
      </div>
      <div>
        <h4 className="font-semibold">Sonraki adım</h4>
        <p>{cause.next_step}</p>
      </div>
      <List title="Yapabileceğiniz güvenli kontroller" items={cause.safe_user_actions} />
      <div className="flex flex-col gap-space-xs sm:flex-row sm:items-center sm:justify-between">
        {onHandoff && (
          <Button variant="secondary" onClick={() => onHandoff(cause)}>
            Ustaya aktar
          </Button>
        )}
        <p className="text-caption text-ink-muted">Kayıt sürümü: {cause.revision}</p>
      </div>
    </article>
  );
}

export function Questions({
  title = "Ayırt edici sorular",
  submitLabel = "Yanıtlarla yeniden değerlendir",
  questions,
  onSubmit,
}: {
  title?: string;
  submitLabel?: string;
  questions: FollowUpQuestion[];
  onSubmit: (answers: Record<string, string>) => void;
}) {
  const [answers, setAnswers] = useState<Record<string, string>>({});
  return (
    <form
      className="flex flex-col gap-space-sm rounded-card border border-surface-border p-space-md"
      onSubmit={(event) => {
        event.preventDefault();
        onSubmit(answers);
      }}
    >
      <h3 className="font-semibold">{title}</h3>
      {questions.map((question) => (
        <fieldset key={question.id} className="flex flex-col gap-space-xs">
          <legend className="mb-space-xs font-medium">{question.text}</legend>
          <div className="flex flex-wrap gap-space-xs">
            {question.options.map((option) => (
              <label
                key={option.id}
                className="flex min-h-11 cursor-pointer items-center gap-space-xs rounded-control border border-surface-border px-space-sm py-space-xs has-checked:border-brand-400 has-checked:bg-brand-500/15"
              >
                <input
                  type="radio"
                  name={question.id}
                  value={option.id}
                  checked={answers[question.id] === option.id}
                  onChange={() => setAnswers((prev) => ({ ...prev, [question.id]: option.id }))}
                  className="size-4 shrink-0 accent-brand-500"
                />
                {option.label}
              </label>
            ))}
          </div>
        </fieldset>
      ))}
      <Button type="submit" disabled={Object.keys(answers).length === 0}>
        {submitLabel}
      </Button>
    </form>
  );
}

function HandoffModal({ summary, onClose }: { summary: string | null; onClose: () => void }) {
  const [copied, setCopied] = useState<"ok" | "failed" | null>(null);
  const close = () => {
    setCopied(null);
    onClose();
  };

  async function copy() {
    try {
      await navigator.clipboard.writeText(summary ?? "");
      setCopied("ok");
    } catch {
      setCopied("failed");
    }
  }

  return (
    <Modal
      open={summary !== null}
      onClose={close}
      title="Ustaya aktar"
      description="Platform üzerinden ustaya doğrudan gönderim henüz açık değil. Bu özeti kopyalayıp ustanıza veya servisinize iletebilirsiniz."
      footer={
        <>
          <Button variant="secondary" onClick={close}>
            Kapat
          </Button>
          <Button onClick={copy}>Özeti kopyala</Button>
        </>
      }
    >
      <Textarea label="Vaka özeti" value={summary ?? ""} readOnly rows={10} />
      {copied === "ok" && <Alert title="Özet kopyalandı" tone="success" />}
      {copied === "failed" && (
        <Alert title="Kopyalanamadı" tone="error">
          Metni seçip elle kopyalayabilirsiniz.
        </Alert>
      )}
    </Modal>
  );
}

type PanelState =
  | { kind: "idle" }
  | { kind: "loading" }
  | { kind: "error"; message: string }
  | { kind: "done"; result: Evaluation };

export function DiagnosisPanel({ item, vehicle }: { item: DiagnosticCase; vehicle: string }) {
  const [state, setState] = useState<PanelState>({ kind: "idle" });
  const [codeText, setCodeText] = useState("");
  const [codeError, setCodeError] = useState<string | null>(null);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [usedCodes, setUsedCodes] = useState<string[]>([]);
  const [handoff, setHandoff] = useState<string | null>(null);

  async function evaluate(nextAnswers: Record<string, string>) {
    const { codes, error } = parseFaultCodes(codeText);
    setCodeError(error);
    if (error) return;
    setAnswers(nextAnswers);
    setUsedCodes(codes);
    setState({ kind: "loading" });
    try {
      const result = await caseApi.evaluate(item.id, { fault_codes: codes, answers: nextAnswers });
      setState({ kind: "done", result });
    } catch (caught) {
      setState({ kind: "error", message: errorMessage(caught) });
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    void evaluate(answers);
  }

  const title = "Olası nedenler";

  if (state.kind === "loading") {
    return <Card title={title} state="loading" stateMessage="Olası nedenler değerlendiriliyor…" />;
  }

  const form = (
    <form className="flex flex-col gap-space-sm" onSubmit={submit} noValidate>
      <Input
        label="Arıza kodu (isteğe bağlı)"
        hint="Arıza tespit cihazından okunan kodları virgülle ayırarak yazın."
        value={codeText}
        onChange={(event) => setCodeText(event.target.value)}
        state={codeError ? "error" : "idle"}
        stateMessage={codeError ?? undefined}
        autoCapitalize="characters"
      />
      <Button type="submit" variant={state.kind === "idle" ? "primary" : "secondary"}>
        {state.kind === "idle" ? "Olası nedenleri değerlendir" : "Yeniden değerlendir"}
      </Button>
    </form>
  );

  if (state.kind === "idle") {
    return (
      <Card title={title} data-state="empty">
        <p className="text-ink-muted">
          Henüz değerlendirme yapılmadı. Belirtileriniz yayımlanmış ve uzman onaylı bilgi tabanıyla
          karşılaştırılır.
        </p>
        {form}
      </Card>
    );
  }

  if (state.kind === "error") {
    return (
      <Card title={title}>
        <Alert title="Değerlendirme yapılamadı" tone="error">
          {state.message}
        </Alert>
        <Button onClick={() => void evaluate(answers)}>Tekrar dene</Button>
        {form}
      </Card>
    );
  }

  const { result } = state;
  const blocked = result.status === "blocked" || isCritical(result.safety.level);
  const causes = blocked ? [] : result.possible_causes;
  const questions = blocked ? [] : result.need_more_information.slice(0, 3);
  const canAnswer =
    questions.length > 0 && Object.keys(answers).length + questions.length <= MAX_ANSWERS;

  return (
    <Card
      title={title}
      state={causes.length ? "success" : "idle"}
      stateMessage={causes.length ? result.message : undefined}
    >
      {blocked ? (
        <Alert title={result.safety.title} tone="error">
          {result.message} {result.safety.drive_advice} {result.safety.support}
          {result.safety.emergency_call && ` ${result.safety.emergency_call}`}
        </Alert>
      ) : (
        causes.length === 0 && (
          <Alert
            title={result.message}
            tone={result.status === "insufficient_data" ? "info" : "warning"}
          >
            {result.referral}
          </Alert>
        )
      )}
      {canAnswer && (
        <Questions
          key={questions.map((q) => q.id).join("|")}
          questions={questions}
          onSubmit={(next) => void evaluate({ ...answers, ...next })}
        />
      )}
      {causes.length > 0 && (
        <ol className="flex flex-col gap-space-md">
          {causes.map((cause) => (
            <li key={cause.fault_id}>
              <SuggestionCard
                cause={cause}
                onHandoff={(c) => setHandoff(handoffSummary(item, vehicle, result, [c], usedCodes))}
              />
            </li>
          ))}
        </ol>
      )}
      {causes.length === 0 && !blocked && (
        <Button
          variant="secondary"
          onClick={() => setHandoff(handoffSummary(item, vehicle, result, [], usedCodes))}
        >
          Ustaya aktar
        </Button>
      )}
      <p className="text-caption text-ink-muted">{result.disclaimer}</p>
      <dl className="flex flex-wrap gap-x-space-lg gap-y-space-2xs rounded-control border border-surface-border bg-surface-muted p-space-sm text-caption">
        <div className="flex min-w-0 gap-space-2xs">
          <dt className="text-ink-muted">Motor sürümü:</dt>
          <dd className="break-all">{result.engine_version}</dd>
        </div>
        {result.kb_version && (
          <div className="flex min-w-0 gap-space-2xs">
            <dt className="text-ink-muted">Bilgi tabanı:</dt>
            <dd className="break-all">{result.kb_version}</dd>
          </div>
        )}
      </dl>
      {!blocked && form}
      <HandoffModal summary={handoff} onClose={() => setHandoff(null)} />
    </Card>
  );
}
