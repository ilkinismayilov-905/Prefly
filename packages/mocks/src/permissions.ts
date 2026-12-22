// Server-side permission matrix — docs/architecture/security.md + ADR-0008 (assignee has none).
import type { Schemas } from "@payproof/api-client";
import type { User } from "./types";

export type Permission = Schemas["Permission"];

const OPERATOR: Permission[] = [
  "VIEW",
  "EDIT_PACKAGE",
  "MANAGE_TASKS",
  "EXPORT_PACKAGE",
  "DELETE_PACKAGE",
  "MANAGE_CUSTOMERS",
  "COMMENT",
];

export const ROLE_PERMISSIONS: Record<User["role"], Permission[]> = {
  operator: OPERATOR,
  approver: [
    "VIEW",
    "EDIT_PACKAGE",
    "MANAGE_TASKS",
    "MANAGE_REQUIREMENTS",
    "MANAGE_CUSTOMERS",
    "APPROVE_PACKAGE",
    "EXPORT_PACKAGE",
    "COMMENT",
    "MODERATE_COMMENTS",
    "MANAGE_RECEIVABLES",
  ],
  readonly: ["VIEW"],
  admin: [
    ...OPERATOR,
    "MANAGE_REQUIREMENTS",
    "MANAGE_COMPANY_POLICY",
    "MODERATE_COMMENTS",
    "MANAGE_RECEIVABLES",
  ],
  assignee: [],
};

export const can = (user: User | undefined, perm: Permission) =>
  !!user && ROLE_PERMISSIONS[user.role].includes(perm);
