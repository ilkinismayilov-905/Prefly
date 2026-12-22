import type { RequestHandler } from "msw";
import { createDemoDb } from "../domain/seed";
import { EventBus } from "../events";
import { syncTabs } from "../tabs";
import type { MockDb, MockDbOptions } from "../store";
import { adminHandlers } from "./admin";
import { approvalHandlers } from "./approval";
import { auditHandlers } from "./audit";
import { authHandlers } from "./auth";
import { commentHandlers } from "./comments";
import { customerHandlers } from "./customers";
import { decisionHandlers } from "./decisions";
import { duplicateHandlers } from "./duplicates";
import { documentHandlers } from "./documents";
import { eventHandlers } from "./events";
import { importHandlers } from "./imports";
import { inboxHandlers } from "./inbox";
import { intakeHandlers } from "./intake";
import { jobHandlers } from "./jobs";
import type { Ctx } from "./http";
import { listHandlers } from "./lists";
import { readHandlers } from "./read";
import { receivableHandlers } from "./receivables";
import { reportHandlers } from "./report";
import { reviewHandlers } from "./review";
import { settingsHandlers } from "./settings";
import { taskHandlers } from "./tasks";

export interface MockApiOptions extends MockDbOptions {
  /** Artificial latency per request (ms). Browser ~400, tests 0. */
  latencyMs?: number;
  /** SSE heartbeat interval of GET /v1/events (ms). Default 15 000 like the server. */
  heartbeatMs?: number;
  /** BroadcastChannel name that keeps same-origin tabs in sync (browser). Off when unset. */
  channel?: string;
}

/** One in-memory demo company + the MSW handlers that serve it. */
export function createMockApi(options: MockApiOptions = {}) {
  let db: MockDb = createDemoDb(options);
  const reset = () => {
    db = createDemoDb(options);
  };
  const events = new EventBus();
  const close = options.channel
    ? syncTabs(
        options.channel,
        events,
        () => db,
        (next) => (db = next),
      )
    : () => {};
  const ctx: Ctx = { db: () => db, events, latencyMs: options.latencyMs ?? 0, reset };
  const handlers: RequestHandler[] = [
    ...authHandlers(ctx),
    ...readHandlers(ctx),
    ...listHandlers(ctx),
    ...auditHandlers(ctx),
    ...reviewHandlers(ctx),
    ...duplicateHandlers(ctx),
    ...documentHandlers(ctx),
    ...intakeHandlers(ctx),
    ...importHandlers(ctx),
    ...inboxHandlers(ctx),
    ...jobHandlers(ctx),
    ...taskHandlers(ctx),
    ...approvalHandlers(ctx),
    ...decisionHandlers(ctx),
    ...commentHandlers(ctx),
    ...reportHandlers(ctx),
    ...adminHandlers(ctx),
    ...settingsHandlers(ctx),
    ...customerHandlers(ctx),
    ...receivableHandlers(ctx),
    ...eventHandlers(ctx, options.heartbeatMs ?? 15_000),
  ];
  return {
    handlers,
    get db() {
      return db;
    },
    /** Live events of successful writes (ADR-0010). */
    events,
    /** Back to the fixtures dataset (demo reset, test isolation). */
    reset,
    /** Leave the tab channel (tests, HMR). */
    close,
  };
}
