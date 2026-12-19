"use client";

import { ApiError } from "@payproof/api-client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { toast } from "sonner";
import { useMe } from "@/features/auth";
import { follow, waitForJob } from "@/features/packages/new-package";
import { confirmGroup, defaultChoice, type GroupChoice } from "./confirm-api";
import {
  addFiles,
  createSession,
  intakeKeys,
  isUsable,
  removeFile,
  type IntakeFile,
} from "./intake-api";
import { classify, getProposal, setKind, type Kind, type Proposal } from "./proposal-api";
import { confirmText } from "./texts-confirm";
import { screenText } from "./texts-screen";
import { selectText } from "./texts-select";

type Group = Proposal["groups"][number];
export interface Outcome {
  text: string;
  packageId?: string;
}

/** State and requests of the upload-review screen; the components stay presentational. */
export function useUploadReview() {
  const client = useQueryClient();
  const me = useMe().data;
  const [sid, setSid] = useState<string>();
  const [files, setFiles] = useState<IntakeFile[]>([]);
  const [local, setLocal] = useState<Record<string, File>>({}); // previews: file id → chosen file
  const [classified, setClassified] = useState(false);
  const [status, setStatus] = useState("");
  const [choices, setChoices] = useState<Record<string, GroupChoice>>({});
  const [outcomes, setOutcomes] = useState<Record<string, Outcome>>({});

  const proposal = useQuery({
    queryKey: intakeKeys.proposal(sid ?? ""),
    queryFn: ({ signal }) => getProposal(sid!, signal),
    enabled: Boolean(sid && classified),
  });
  const refresh = () => client.invalidateQueries({ queryKey: intakeKeys.proposal(sid ?? "") });
  const fail = (e: unknown) => {
    if (e instanceof ApiError && e.details.reason === "SESSION_EXPIRED") {
      setSid(undefined);
      setFiles([]);
      setClassified(false);
      return toast.error(screenText.expired);
    }
    toast.error(e instanceof Error ? e.message : String(e));
  };

  const upload = useMutation({
    mutationFn: async (chosen: File[]) => {
      const id = sid ?? (await createSession()).id;
      const added = await addFiles(id, chosen);
      const next = await (added.some(isUsable) ? classify(id) : undefined);
      return { id, added, chosen, next };
    },
    onSuccess: ({ id, added, chosen, next }) => {
      setSid(id);
      setFiles((all) => [...all, ...added]);
      setLocal((all) => ({
        ...all,
        ...Object.fromEntries(added.map((f, i) => [f.id, chosen[i]!])),
      }));
      setStatus(selectText.checked(added.length, added.filter((f) => !isUsable(f)).length));
      if (next) {
        client.setQueryData(intakeKeys.proposal(id), next);
        setClassified(true);
      }
    },
    onError: fail,
  });

  const remove = useMutation({
    mutationFn: (f: IntakeFile) => removeFile(sid!, f.id),
    onSuccess: (_, f) => {
      setFiles((all) => all.filter((x) => x.id !== f.id));
      void refresh();
    },
    onError: fail,
  });

  const changeKind = useMutation({
    mutationFn: ({ id, kind }: { id: string; kind: Kind }) => setKind(sid!, id, kind),
    onSuccess: (next) => client.setQueryData(intakeKeys.proposal(sid!), next),
    onError: fail,
  });

  const choiceOf = (g: Group) => choices[g.invoice_file_id] ?? defaultChoice(g, me?.id ?? "");
  const say = (g: Group, text: string, packageId?: string) =>
    setOutcomes((o) => ({ ...o, [g.invoice_file_id]: { text, packageId } }));
  const confirm = useMutation({
    mutationFn: ({ group }: { group: Group }) =>
      confirmGroup(sid!, group.invoice_file_id, choiceOf(group)),
    onSuccess: async (result, { group }) => {
      const label =
        proposal.data?.files.find((f) => f.file_id === group.invoice_file_id)?.file_name ?? "";
      if (result.state === "already") say(group, confirmText.already);
      else if (result.accepted.package_id) {
        say(group, confirmText.created, result.accepted.package_id);
        void follow(
          client,
          result.accepted.job_id,
          result.accepted.package_id,
          label.replace(/\.[^.]+$/, ""),
        );
      } else {
        // no package: the job only says why (e.g. a duplicate invoice)
        const job = await waitForJob(result.accepted.job_id);
        say(group, job.error?.message ?? confirmText.failed);
      }
      void refresh();
    },
    onError: (e, { group }) => say(group, e instanceof Error ? e.message : confirmText.failed),
  });

  return {
    files,
    local,
    status,
    proposal: proposal.data,
    sid,
    uploading: upload.isPending,
    upload: upload.mutate,
    remove: remove.mutate,
    changeKind: changeKind.mutate,
    choiceOf,
    outcomes,
    confirm: confirm.mutate,
    confirmingId: confirm.isPending ? confirm.variables?.group.invoice_file_id : undefined,
    setChoice: (g: Group, c: GroupChoice) =>
      setChoices((all) => ({ ...all, [g.invoice_file_id]: c })),
    /** Files picked in groups other than `g`. */
    takenBy: (g: Group) =>
      new Set(
        (proposal.data?.groups ?? [])
          .filter((x) => x.invoice_file_id !== g.invoice_file_id)
          .flatMap((x) => [choiceOf(x).order, choiceOf(x).delivery])
          .filter(Boolean),
      ),
  };
}
