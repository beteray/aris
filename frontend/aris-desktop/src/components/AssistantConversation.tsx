import { Bot, LockKeyhole, UserRound } from "lucide-react";
import type { CoreResponse, PendingAction } from "../lib/arisApi";
import { CoreResultPanel } from "./CoreResultPanel";

export interface AssistantExchange {
  id: string;
  prompt: string | null;
  response: CoreResponse | null;
  error: string;
  createdAt: string;
}

export function AssistantConversation({ exchanges, pendingAction }: { exchanges: AssistantExchange[]; pendingAction: PendingAction | null }) {
  if (exchanges.length === 0) return null;
  return <section className="assistant-conversation" aria-label="A.R.I.S. conversation">
    {exchanges.map((exchange, index) => <article className="conversation-exchange" key={exchange.id}>
      {exchange.prompt && <div className="message-row user-message"><div className="message-avatar"><UserRound size={14} /></div><div><span>You</span><p>{exchange.prompt}</p></div></div>}
      <div className="message-row assistant-message">
        <div className="message-avatar aris-avatar"><Bot size={15} /></div>
        <div className="assistant-response">
          <div className="assistant-response-label"><span>A.R.I.S.</span><small><LockKeyhole size={11} /> Local Core response</small></div>
          <CoreResultPanel response={exchange.response} pendingAction={index === exchanges.length - 1 ? pendingAction : null} error={exchange.error} />
        </div>
      </div>
    </article>)}
  </section>;
}
