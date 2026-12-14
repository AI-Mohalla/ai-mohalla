import { Suspense } from "react";
import { ChatWorkspace } from "./chat-workspace";

export default function Page() {
    return (
        <Suspense fallback={<p role="status">Loading Chat Mode…</p>}>
            <ChatWorkspace />
        </Suspense>
    );
}
