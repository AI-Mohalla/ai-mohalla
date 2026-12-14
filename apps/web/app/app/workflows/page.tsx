import { Suspense } from "react";
import { WorkflowStudio } from "./workflow-studio";

export default function WorkflowsPage() {
    return (
        <Suspense fallback={<p role="status">Loading Developer Mode…</p>}>
            <WorkflowStudio />
        </Suspense>
    );
}
