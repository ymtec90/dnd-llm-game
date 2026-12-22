import { useState } from "react";
import { Send } from "lucide-react";
import { TRANSLATIONS } from "../../lib/i18n";

type ActionComposerProps = {
  disabled: boolean;
  pendingRoll: boolean;
  onSubmit: (content: string) => Promise<boolean> | void;
};

export function ActionComposer({ disabled, pendingRoll, onSubmit }: ActionComposerProps) {
  const [text, setText] = useState("");

  async function submit() {
    const trimmed = text.trim();
    if (!trimmed || disabled) return;
    setText("");
    await onSubmit(trimmed);
  }

  return (
    <div className="composer">
      <textarea
        className="textarea"
        value={text}
        disabled={disabled}
        placeholder={
          pendingRoll ? TRANSLATIONS.resolvePendingRoll : TRANSLATIONS.describeAction
        }
        aria-label="Ação do jogador"
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            void submit();
          }
        }}
      />
      <button
        type="button"
        className="btn btn-primary"
        disabled={disabled || !text.trim()}
        onClick={() => void submit()}
      >
        <Send size={15} />
        {TRANSLATIONS.sendAction}
      </button>
    </div>
  );
}
