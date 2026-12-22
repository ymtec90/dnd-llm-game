import { useState } from "react";
import { ChevronDown, ChevronUp } from "lucide-react";
import { formatDatePtBr, summarizeTurn } from "../../lib/format";
import { TRANSLATIONS, translateSpeaker } from "../../lib/i18n";
import type { AdventureMessage } from "../../types/game";

type TimelineTabProps = {
  messages: AdventureMessage[];
};

export function TimelineTab({ messages }: TimelineTabProps) {
  const [expandedId, setExpandedId] = useState<number | null>(null);
  const recent = [...messages].reverse();

  if (!recent.length) {
    return <div className="empty-card">{TRANSLATIONS.noMessages}</div>;
  }

  return (
    <div className="sidebar-scroll">
      {recent.map((msg) => {
        const isExpanded = expandedId === msg.id;
        return (
          <div key={msg.id} className="timeline-item">
            <button
              type="button"
              className="timeline-trigger"
              onClick={() => setExpandedId(isExpanded ? null : msg.id)}
              aria-expanded={isExpanded}
            >
              <div className="timeline-trigger-top">
                <span>{translateSpeaker(msg.speaker)}</span>
                <span className="banner-actions">
                  {msg.created_at ? <span className="muted">{formatDatePtBr(msg.created_at)}</span> : null}
                  {isExpanded ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
                </span>
              </div>
              {!isExpanded ? (
                <div className="timeline-preview">{summarizeTurn(msg.content, 92)}</div>
              ) : null}
            </button>
            {isExpanded ? <div className="timeline-full">{msg.content}</div> : null}
          </div>
        );
      })}
    </div>
  );
}
