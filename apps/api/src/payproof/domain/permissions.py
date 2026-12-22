"""The single permission matrix (docs/architecture/security.md); the UI mirrors it via /me."""

from enum import StrEnum

from payproof.domain.enums import Role


class Permission(StrEnum):
    VIEW = "VIEW"
    EDIT_PACKAGE = "EDIT_PACKAGE"  # upload, correct extraction, confirm link, record signature
    MANAGE_TASKS = "MANAGE_TASKS"
    MANAGE_REQUIREMENTS = "MANAGE_REQUIREMENTS"  # approve a customer's rule set
    MANAGE_CUSTOMERS = "MANAGE_CUSTOMERS"  # customer profile: create, edit, archive
    APPROVE_PACKAGE = "APPROVE_PACKAGE"  # approve a ready package
    EXPORT_PACKAGE = "EXPORT_PACKAGE"
    DELETE_PACKAGE = "DELETE_PACKAGE"  # never-approved packages only
    MANAGE_COMPANY_POLICY = "MANAGE_COMPANY_POLICY"  # maker-checker switch (B-38b)
    COMMENT = "COMMENT"  # write, edit and hide one's own internal comments (B-42)
    MODERATE_COMMENTS = "MODERATE_COMMENTS"  # hide anyone's comment, read hidden text (B-42)
    MANAGE_RECEIVABLES = "MANAGE_RECEIVABLES"  # record payments and reversals (B-45a)


_OPERATOR = frozenset(
    {
        Permission.VIEW,
        Permission.EDIT_PACKAGE,
        Permission.MANAGE_TASKS,
        Permission.MANAGE_CUSTOMERS,
        Permission.EXPORT_PACKAGE,
        Permission.DELETE_PACKAGE,
        Permission.COMMENT,
    }
)

ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.OPERATOR: _OPERATOR,
    Role.APPROVER: frozenset(
        {
            Permission.VIEW,
            Permission.EDIT_PACKAGE,
            Permission.MANAGE_TASKS,
            Permission.MANAGE_REQUIREMENTS,
            Permission.MANAGE_CUSTOMERS,
            Permission.APPROVE_PACKAGE,
            Permission.EXPORT_PACKAGE,
            Permission.COMMENT,
            Permission.MODERATE_COMMENTS,
            Permission.MANAGE_RECEIVABLES,
        }
    ),
    Role.READONLY: frozenset({Permission.VIEW}),  # the auditor reads comments, never writes
    # P0: admin manages rules but does not approve packages (four-eyes stays with approvers)
    Role.ADMIN: _OPERATOR
    | {
        Permission.MANAGE_REQUIREMENTS,
        Permission.MANAGE_COMPANY_POLICY,
        Permission.MODERATE_COMMENTS,
        Permission.MANAGE_RECEIVABLES,
    },
    Role.ASSIGNEE: frozenset(),  # ADR-0008: task assignee only, cannot sign in
}


def can(role: Role, permission: Permission) -> bool:
    return permission in ROLE_PERMISSIONS[role]
