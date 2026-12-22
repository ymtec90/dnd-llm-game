import { useEffect, useRef } from "react";
import { Loader2 } from "lucide-react";
import { parseSceneBlocks } from "../../lib/format";
import { TRANSLATIONS, translateSpeaker } from "../../lib/i18n";
import type { AdventureMessage } from "../../types/game";

type SceneViewportProps = {
  messages: AdventureMessage[];
  streamingText: string;
  awaitingFirstToken: boolean;
};

function NarrationContent({ content }: { content: string }) {
  const blocks = parseSceneBlocks(content);
  if (!blocks.length) {
    return <p className="scene-paragraph">{content}</p>;
  }

  return (
    <>
      {blocks.map((block, index) =>
        block.kind === "companion" ? (
          <p key={index} className="companion-dialogue">
            <span className="companion-name">[{block.speaker}]:</span>
            <span>{block.text}</span>
          </p>
        ) : (
          <p key={index} className="scene-paragraph">
            {block.text}
          </p>
        )
      )}
    </>
  );
}

export function SceneViewport({
  messages,
  streamingText,
  awaitingFirstToken
}: SceneViewportProps) {
  const endRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages.length, streamingText, awaitingFirstToken]);

  return (
    <section className="scene-viewport" aria-label="Narração da cena" aria-live="polite">
      {messages.length === 0 && !streamingText && !awaitingFirstToken ? (
        <div className="empty-card">{TRANSLATIONS.noMessages}</div>
      ) : null}

      {messages.map((message) => {
        if (message.speaker === "Player") {
          return (
            <div key={message.id} className="scene-entry scene-entry-player">
              <span className="scene-speaker">{translateSpeaker(message.speaker)}</span>
              <div>{message.content}</div>
            </div>
          );
        }

        if (message.speaker === "Roll" || message.speaker === "System") {
          const entryClass =
            message.speaker === "Roll" ? "scene-entry-roll" : "scene-entry-system";
          return (
            <div key={message.id} className={`scene-entry ${entryClass}`}>
              <strong>{translateSpeaker(message.speaker)}:</strong> {message.content}
            </div>
          );
        }

        return (
          <article key={message.id} className="scene-entry scene-entry-dm">
            <span className="scene-speaker">{translateSpeaker(message.speaker)}</span>
            <NarrationContent content={message.content} />
          </article>
        );
      })}

      {streamingText ? (
        <article className="scene-entry scene-entry-dm">
          <span className="scene-speaker">{translateSpeaker("DM")}</span>
          <NarrationContent content={streamingText} />
        </article>
      ) : null}

      {awaitingFirstToken ? (
        <div className="thinking-indicator">
          <Loader2 size={16} className="spin" />
          <span>{TRANSLATIONS.masterThinking}</span>
        </div>
      ) : null}

      <div ref={endRef} />
    </section>
  );
}
