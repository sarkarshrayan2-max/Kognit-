# KOGNIT RBAC Permission Matrix

| Capability | `super_admin` | `admin` | `teacher` | `student` |
|---|---|---|---|---|
| Create / modify / demote `super_admin` | Yes (cannot remove last active) | No | No | No |
| Create / modify `admin` | Yes | No | No | No |
| Create / manage `teacher` & `student` | Yes | Yes | No | No |
| Suspend / reactivate accounts | Yes (except self / last `super_admin`) | `teacher` & `student` only | No | No |
| Assign courses to teachers / enroll students | Yes | Yes | No | No |
| Upload / delete PDFs | All courses | All courses | Assigned courses only | No |
| Create courses | Yes | Yes | No | No |
| Import attendance CSV | Yes | Yes | No | No |
| Update attendance policy thresholds | Yes | No | No | No |
| Update role-wide quotas | Yes | No | No | No |
| Override individual user quotas | Yes | `teacher` & `student` only | No | No |
| View student activity | All (audited) | All (audited) | Assigned courses only (audited) | Own only |
| View persistent audit logs | Yes | Yes | No | No |
| View institutional analytics | Yes | Yes | Assigned courses only | No |
| Use AI assistant (`/chat/stream`) | Yes (quota) | Yes (quota) | Yes (quota) | Yes (quota + course access) |
