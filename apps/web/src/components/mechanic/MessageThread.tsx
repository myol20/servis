"use client";

import { useState, type FormEvent } from "react";
import { Alert, Button, Card, Select, Textarea } from "@/components/ui";
import { ErrorCard } from "@/components/vehicles/shared";
import { formatDate } from "@/lib/cases";
import {
  isGone,
  messageKindLabels,
  plainText,
  type CaseMessage,
  type MessageChannel,
  type MessageKind,
} from "@/lib/mechanic";
import { useResource } from "@/lib/useResource";
import { FeedbackAlert, useAction } from "./shared";

interface Props {
  channel: MessageChannel;
  canSend: boolean;
  mechanic?: boolean;
  onGone?: () => void;
}

function Thread({
  initial,
  channel,
  canSend,
  mechanic,
  onGone,
}: Props & { initial: CaseMessage[] }) {
  const [messages, setMessages] = useState(initial);
  const [body, setBody] = useState("");
  const [kind, setKind] = useState<MessageKind>("message");
  const [missing, setMissing] = useState(false);
  const action = useAction(onGone);

  function submit(event: FormEvent) {
    event.preventDefault();
    const text = body.trim();
    setMissing(!text);
    if (!text) return;
    void action.run(async () => {
      const sent = await channel.send(text, mechanic ? kind : "message");
      setMessages((prev) => [...prev, sent]);
      setBody("");
      setKind("message");
      return "Mesajınız gönderildi.";
    });
  }

  return (
    <Card title="Mesajlar">
      {messages.length === 0 ? (
        <p className="text-ink-muted">Henüz mesaj yok.</p>
      ) : (
        <ol
          aria-label="Mesaj geçmişi"
          className="flex max-h-96 flex-col gap-space-sm overflow-y-auto"
        >
          {messages.map((message) => (
            <li
              key={message.id}
              className={`max-w-[90%] rounded-control border border-surface-border p-space-sm ${
                message.mine ? "self-end bg-brand-500/15" : "self-start bg-surface-muted"
              }`}
            >
              <p className="text-caption text-ink-muted">
                {message.mine ? "Siz" : message.sender === "mechanic" ? "Usta" : "Araç sahibi"}
                {message.kind !== "message" && ` · ${messageKindLabels[message.kind]}`} ·{" "}
                {formatDate(message.created_at)}
              </p>
              <p className="break-words whitespace-pre-wrap">{plainText(message.body)}</p>
            </li>
          ))}
        </ol>
      )}
      <Button
        variant="ghost"
        disabled={action.busy}
        onClick={() =>
          action.run(async () => {
            setMessages(await channel.list());
          })
        }
      >
        Mesajları yenile
      </Button>
      {canSend ? (
        <form className="flex flex-col gap-space-sm" onSubmit={submit} noValidate>
          {mechanic && (
            <Select
              label="Mesaj türü"
              value={kind}
              onChange={(event) => setKind((event.target.value || "message") as MessageKind)}
              options={(Object.keys(messageKindLabels) as MessageKind[]).map((value) => ({
                value,
                label: messageKindLabels[value],
              }))}
            />
          )}
          <Textarea
            label="Mesajınız"
            rows={3}
            maxLength={2000}
            value={body}
            onChange={(event) => setBody(event.target.value)}
            state={missing ? "error" : "idle"}
            stateMessage={missing ? "Bir mesaj yazın." : undefined}
          />
          <Button
            type="submit"
            state={action.busy ? "loading" : "idle"}
            stateMessage="Gönderiliyor…"
          >
            Gönder
          </Button>
        </form>
      ) : (
        <Alert title="Mesajlaşma kapalı">
          Mesajlaşma, usta vakayı kabul ettiğinde ve paylaşım onayı açıkken kullanılabilir.
        </Alert>
      )}
      <FeedbackAlert feedback={action.feedback} onDismiss={action.dismiss} />
    </Card>
  );
}

export function MessageThread(props: Props) {
  const resource = useResource(props.channel.key, async (signal) => {
    try {
      return await props.channel.list(signal);
    } catch (error) {
      if (props.onGone && isGone(error)) props.onGone();
      throw error;
    }
  });
  if (resource.status === "loading") {
    return <Card title="Mesajlar" state="loading" stateMessage="Mesajlar yükleniyor…" />;
  }
  if (resource.status === "error" || !resource.data) {
    return <ErrorCard message={resource.error} onRetry={resource.reload} />;
  }
  return <Thread initial={resource.data} {...props} />;
}
