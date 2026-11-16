"use client";

import { createContext, useCallback, useContext, useRef, type ReactNode } from "react";
import type { Run } from "./client";

// In-memory only: survives workspace navigation, disappears with the account shell.
const TaskCache = createContext<{
    get: (id: string) => Run | undefined;
    put: (run: Run) => void;
}>({ get: () => undefined, put: () => {} });

export function TaskCacheProvider({ children }: { children: ReactNode }) {
    const runs = useRef(new Map<string, Run>());
    const get = useCallback((id: string) => runs.current.get(id), []);
    const put = useCallback((run: Run) => {
        runs.current.delete(run.run_id);
        runs.current.set(run.run_id, run);
        if (runs.current.size > 10) runs.current.delete(runs.current.keys().next().value!);
    }, []);
    return <TaskCache.Provider value={{ get, put }}>{children}</TaskCache.Provider>;
}

export function useTaskCache() { return useContext(TaskCache); }
