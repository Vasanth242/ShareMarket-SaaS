# ADR-0005 — Explicit RBAC + object-level authorization

**Status:** Accepted

## Context
Must enforce fine-grained access and prevent IDOR/BOLA/cross-user access. Frontend checks are
insufficient.

## Decision
Explicit `Role/Permission/UserRole/RolePermission` with a central `PermissionService`, plus
mandatory object-level checks and user-scoped querysets on every owned object.

## Consequences
- Consistent, testable authorization.
- More explicit tables/joins than Django's built-in permissions alone.
- Every new object type must register its ownership policy.
