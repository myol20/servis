"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { Questions, SuggestionCard } from "@/components/cases/DiagnosisPanel";
import { CriticalAlert, Guidance, LevelBadge } from "@/components/cases/TriageView";
import { Alert, Badge, Button, Card, EmptyState, Icon, Select, Textarea } from "@/components/ui";
import { ErrorCard, LinkButton } from "@/components/vehicles/shared";
import { VehicleShell } from "@/components/vehicles/VehicleShell";
import { errorMessage } from "@/lib/api";
import { askApi, MAX_QUESTION, MAX_TURNS, type AskAnswer } from "@/lib/ask";
import { isCritical } from "@/lib/cases";
import { useResource } from "@/lib/useResource";
import { formatKm, vehicleApi, vehicleTitle, type Vehicle } from "@/lib/vehicles";

const examples = [
  "Klima soğutmuyor, neden olabilir?",
  "Araç sabahları zor çalışıyor",
  "Kasisten geçerken süspansiyondan ses geliyor",
];

interface Turn {
  question: string;
  answer: AskAnswer;
}

const isBlocked = (answer: AskAnswer) =>
  answer.status === "blocked" || isCritical(answer.safety.level);

function AnswerCard({
  answer,
  onAnswer,
}: {
  answer: AskAnswer;
  /** Only the latest answer can be continued. */
  onAnswer?: (answers: Record<string, string>) => void;
}) {
  // The API already sends no cause here; a blocked answer never renders one either way.
  const blocked = isBlocked(answer);
  const matches = blocked ? [] : answer.matches;
  const checks = blocked ? [] : answer.safety.safe_checks;
  const { level } = answer.safety;
  return (
    <article
      aria-label="Usta yanıtı"
      className="flex min-w-0 flex-col gap-space-md rounded-card border border-surface-border bg-surface p-space-md sm:mr-space-xl"
    >
      <div className="flex flex-wrap items-center gap-space-xs">
        <span className="flex size-9 items-center justify-center rounded-full bg-brand-600 text-white">
          <Icon name="wrench" />
        </span>
        <h2 className="font-semibold">Usta yanıtı</h2>
        <Badge>Otomatik yanıt</Badge>
        <LevelBadge level={level} />
      </div>
      <p className="flex items-center gap-space-xs text-caption text-ink-muted">
        <Icon name="car" className="size-4" />
        <span className="min-w-0 break-words">
          {answer.vehicle.label} · {formatKm(answer.vehicle.mileage_km)}
        </span>
      </p>
      <div className="flex flex-col gap-space-xs break-words">
        {answer.reply.map((line) => (
          <p key={line}>{line}</p>
        ))}
      </div>
      {level === "normal" ? (
        <p className="text-caption text-ink-muted">{answer.safety.drive_advice}</p>
      ) : (
        <div
          className={`rounded-control border p-space-sm ${
            blocked
              ? "border-danger-border bg-danger-soft"
              : "border-warning-border bg-warning-soft"
          }`}
        >
          <Guidance triage={answer.safety} />
        </div>
      )}
      {matches.length > 0 && (
        <ol aria-label="Olası nedenler" className="flex flex-col gap-space-md">
          {matches.map((match) => (
            <li key={match.fault_id}>
              <SuggestionCard cause={match} seenBefore={match.seen_before} />
            </li>
          ))}
        </ol>
      )}
      {!blocked && onAnswer && answer.questions.length > 0 && (
        <Questions
          key={answer.questions.map((question) => question.id).join("|")}
          title={
            answer.status === "safety_questions_pending" ? "Güvenlik sorusu" : "Birkaç kısa soru"
          }
          submitLabel="Yanıtları gönder"
          questions={answer.questions}
          onSubmit={onAnswer}
        />
      )}
      {checks.length > 0 && (
        <div>
          <h3 className="font-semibold">Yapabileceğiniz güvenli kontroller</h3>
          <ul className="mt-space-2xs list-disc space-y-space-2xs pl-space-lg">
            {checks.map((check) => (
              <li key={check}>{check}</li>
            ))}
          </ul>
        </div>
      )}
      <div className="flex flex-col gap-space-sm rounded-control border border-surface-border bg-surface-muted p-space-sm">
        {matches.length === 0 && (
          <div>
            <h3 className="font-semibold">Sonraki adım</h3>
            <p>{answer.next_step}</p>
          </div>
        )}
        <div className="flex flex-wrap gap-space-sm">
          <LinkButton href={`/vakalar/yeni?arac=${encodeURIComponent(answer.vehicle.id)}`}>
            Arıza bildir
          </LinkButton>
          <LinkButton href="/servisler" variant="secondary">
            Servis bul
          </LinkButton>
          {!answer.vehicle.variant_verified && (
            <LinkButton
              href={`/araclar/${encodeURIComponent(answer.vehicle.id)}`}
              variant="secondary"
            >
              Araç profilini aç
            </LinkButton>
          )}
        </div>
      </div>
      <p className="text-caption text-ink-muted">{answer.disclaimer}</p>
    </article>
  );
}

function Conversation({ vehicle }: { vehicle: Vehicle }) {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [text, setText] = useState("");
  const [missing, setMissing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [warning, setWarning] = useState<AskAnswer | null>(null);
  const lastRef = useRef<HTMLLIElement>(null);

  const last = turns.at(-1);
  const blocked = last !== undefined && isBlocked(last.answer);

  useEffect(() => {
    if (turns.length > 0) lastRef.current?.scrollIntoView?.({ block: "start", behavior: "smooth" });
  }, [turns]);

  async function send(question: string, previous: Turn[], nextAnswers: Record<string, string>) {
    setBusy(true);
    setError(null);
    try {
      const answer = await askApi.ask(vehicle.id, {
        question,
        history: previous.map((turn) => turn.question),
        answers: nextAnswers,
      });
      setAnswers(nextAnswers);
      setTurns([...previous, { question, answer }]);
      setText((current) => (current.trim() === question ? "" : current));
      if (isBlocked(answer)) setWarning(answer);
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setBusy(false);
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    const question = text.trim();
    setMissing(!question);
    if (question) void send(question, turns, answers);
  }

  function restart() {
    setTurns([]);
    setAnswers({});
    setText("");
    setError(null);
    setMissing(false);
  }

  if (warning) {
    return (
      <CriticalAlert
        triage={warning.safety}
        acknowledgeLabel="Uyarıyı okudum, yanıtı göster"
        onAcknowledge={() => setWarning(null)}
      />
    );
  }

  return (
    <div className="flex flex-col gap-space-md">
      {turns.length === 0 && (
        <Card title="Aklınızdaki soruyu yazın">
          <p className="text-ink-muted">
            Sorunuz önce güvenlik kontrolünden geçer, sonra onaylı bilgi tabanıyla karşılaştırılır.
            Yanıt otomatik hazırlanır; gerçek bir usta yazmaz ve sorunuz kaydedilmez.
          </p>
          <div className="flex flex-wrap gap-space-xs">
            {examples.map((example) => (
              <button
                key={example}
                type="button"
                onClick={() => setText(example)}
                className="min-h-11 rounded-full border border-surface-border bg-surface-muted px-space-sm text-left text-caption font-medium text-ink-muted hover:border-brand-400 hover:text-ink"
              >
                {example}
              </button>
            ))}
          </div>
        </Card>
      )}
      {turns.length > 0 && (
        <ol aria-label="Soru ve yanıtlar" className="flex flex-col gap-space-md">
          {turns.map((turn, index) => {
            const isLast = index === turns.length - 1;
            return (
              <li
                key={index}
                ref={isLast ? lastRef : undefined}
                className="flex scroll-mt-20 flex-col gap-space-sm"
              >
                <p className="max-w-[90%] self-end rounded-card border border-surface-border bg-brand-500/15 p-space-sm break-words whitespace-pre-wrap">
                  <span className="sr-only">Sorunuz: </span>
                  {turn.question}
                </p>
                <AnswerCard
                  answer={turn.answer}
                  onAnswer={
                    isLast && !busy
                      ? (next) =>
                          void send(turn.question, turns.slice(0, -1), { ...answers, ...next })
                      : undefined
                  }
                />
              </li>
            );
          })}
        </ol>
      )}
      {error && (
        <Alert title="Yanıt alınamadı" tone="error">
          {error}
        </Alert>
      )}
      {blocked || turns.length >= MAX_TURNS ? (
        <Card>
          <p className="text-ink-muted">
            {blocked
              ? "Güvenlik uyarısı nedeniyle bu konu kapatıldı. Önce uyarıdaki adımları izleyin."
              : "Bu konuşma için soru sınırına ulaştınız."}
          </p>
          <Button variant="secondary" onClick={restart}>
            Yeni konu başlat
          </Button>
        </Card>
      ) : (
        <Card>
          <form className="flex flex-col gap-space-sm" onSubmit={submit} noValidate>
            <Textarea
              label={turns.length === 0 ? "Sorunuz" : "Devam sorunuz"}
              rows={3}
              maxLength={MAX_QUESTION}
              value={text}
              onChange={(event) => setText(event.target.value)}
              state={missing && !text.trim() ? "error" : "idle"}
              stateMessage={missing && !text.trim() ? "Bir soru yazın." : undefined}
            />
            <div className="flex flex-wrap gap-space-sm">
              <Button
                type="submit"
                state={busy ? "loading" : "idle"}
                stateMessage="Yanıt hazırlanıyor…"
              >
                Ustaya sor
              </Button>
              {turns.length > 0 && (
                <Button variant="ghost" disabled={busy} onClick={restart}>
                  Yeni konu başlat
                </Button>
              )}
            </div>
          </form>
        </Card>
      )}
    </div>
  );
}

export function AskPanel({ vehicleId }: { vehicleId?: string }) {
  const resource = useResource("ask-vehicles", (signal) => vehicleApi.list(signal));
  const [selected, setSelected] = useState(vehicleId ?? "");

  if (resource.status === "loading") {
    return <Card state="loading" stateMessage="Araçlarınız yükleniyor…" />;
  }
  if (resource.status === "error" || !resource.data) {
    return <ErrorCard message={resource.error} onRetry={resource.reload} />;
  }
  const [first] = resource.data;
  if (!first) {
    return (
      <EmptyState
        title="Önce bir araç ekleyin"
        description="Yanıtın aracınıza göre hazırlanması için kayıtlı bir araç gerekir."
        action={<LinkButton href="/araclar/yeni">Araç ekle</LinkButton>}
      />
    );
  }
  const vehicle = resource.data.find((item) => item.id === selected) ?? first;
  return (
    <div className="flex flex-col gap-space-md">
      <Card>
        <Select
          label="Hangi araç için soruyorsunuz?"
          hint="Aracı değiştirirseniz yeni bir konuşma başlar."
          options={resource.data.map((item) => ({
            value: item.id,
            label: item.variant
              ? `${vehicleTitle(item)} · ${item.variant.make_name} ${item.variant.model_name} ${item.variant.model_year}`
              : vehicleTitle(item),
          }))}
          value={vehicle.id}
          onChange={(event) => setSelected(event.target.value || vehicle.id)}
        />
      </Card>
      <Conversation key={vehicle.id} vehicle={vehicle} />
    </div>
  );
}

export function AskPage({ vehicleId }: { vehicleId?: string }) {
  return (
    <VehicleShell
      title="Ustaya Sor"
      description="Aracınızla ilgili sorunuza güvenlik kontrolünden geçen, kaynaklı bir ön yanıt alın."
      narrow
    >
      {() => <AskPanel vehicleId={vehicleId} />}
    </VehicleShell>
  );
}
