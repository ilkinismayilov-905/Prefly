import { unwrap, type ApiError, type Schemas } from "@payproof/api-client";
import { tasksText } from "@payproof/api-client/i18n";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { keepFocusOnPage } from "@/components/ui/restore-focus";
import { dashboardKeys } from "@/features/dashboard";
import { packageKeys } from "@/features/packages";
import { api } from "@/lib/api";
import { taskKeys } from "./queries";

type Task = Schemas["Task"];

/** What a submitted task came back as: the system resolves it only when its rule passes. */
function submittedToast(before: Task, after: Task) {
  if (after.status === "RESOLVED") return toast.success(tasksText.resolvedToast(after.number));
  if (after.status === "IN_PROGRESS")
    return toast.warning(tasksText.stillFailing(after.number, before.rule_id));
  toast.info(tasksText.sentForRecheck(after.number));
}

/** Tasks show in the list, the sidebar badge, the package detail and the dashboard. */
function useRefresh() {
  const client = useQueryClient();
  return () =>
    Promise.all([
      client.invalidateQueries({ queryKey: taskKeys.all }),
      client.invalidateQueries({ queryKey: packageKeys.all }),
      client.invalidateQueries({ queryKey: dashboardKeys.all }),
    ]);
}

export interface NewTask {
  rule_id: string;
  assignee_id: string;
  step: string;
  due_date: string;
  comment?: string;
}

export function useCreateTask(packageId: string) {
  const refresh = useRefresh();
  return useMutation<Task, ApiError, NewTask>({
    mutationFn: (body) =>
      unwrap(
        api.POST("/v1/packages/{package_id}/tasks", {
          params: { path: { package_id: packageId } },
          body,
        }),
      ),
    onSettled: refresh, // also after TASK_ALREADY_OPEN: show the task that exists
  });
}

/** Moves a task one step forward; RESOLVED is never sent — only the system sets it. */
export function useAdvanceTask() {
  const refresh = useRefresh();
  return useMutation<
    Task,
    ApiError,
    { task: Task; status: "IN_PROGRESS" | "SUBMITTED_FOR_RECHECK" }
  >({
    mutationFn: ({ task, status }) =>
      unwrap(
        api.PATCH("/v1/tasks/{task_id}", {
          params: { path: { task_id: task.id } },
          body: { status },
        }),
      ),
    // Hook-level, not a per-call callback: React Query skips per-call callbacks once the
    // calling component has unmounted (its row remounts on re-render or leaves the tab).
    onSuccess: (after, { task, status }) => {
      keepFocusOnPage();
      if (status === "IN_PROGRESS") toast.info(tasksText.taken(after.number));
      else submittedToast(task, after);
    },
    onSettled: refresh,
  });
}

export function useCancelTask() {
  const refresh = useRefresh();
  return useMutation<unknown, ApiError, Task>({
    mutationFn: (task) =>
      unwrap(api.DELETE("/v1/tasks/{task_id}", { params: { path: { task_id: task.id } } })),
    onSettled: refresh,
  });
}
