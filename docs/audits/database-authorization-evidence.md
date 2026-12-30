# Database authorization evidence

This page records the evidence for [database authorization](https://knowledge-base.duyne.workers.dev/docs/databases/postgresql/authorization/):
a runtime test in a container, two fresh Kind bring-ups and their drift drills.
It is for anyone who checks what the design was measured on. The design itself
and the lab that re-runs the experiments are on that page.

Membership options written as three letters on this page, such as `f/t/f`, are in
the order inherit, set, admin. The tables name their own columns.

## Runtime test

**Runtime test, 2026-10-14**, `postgres:18-alpine` container with the bootstrap
roles CNPG would create (`authz_admin`, `db_authz IN ROLE authz_admin`,
`review_runtime`), `apply.sh` run as `db_authz`, and the real review-service
binary (`d14e06f`, `migratex/v0.39.0`) running `migrate` and `seed` as
`review_migrator` with no role variable:

```text
     role       |     member      |   grantor   | adm | inh | set
-----------------+-----------------+-------------+-----+-----+-----
 authz_admin     | db_authz        | postgres    | f   | t   | t
 review_migrator | authz_admin     | authz_admin | f   | t   | t
 review_migrator | authz_admin     | postgres    | t   | f   | f
 review_owner    | authz_admin     | authz_admin | f   | t   | t
 review_owner    | authz_admin     | postgres    | t   | f   | f
 review_owner    | review_migrator | authz_admin | f   | f   | t

 review_migrator | rolcanlogin t | rolinherit f | {role=review_owner}

 S | public | {review_runtime=rU/review_owner}
 f | -      | {review_owner=X/review_owner}
 r | public | {review_runtime=arwd/review_owner}

 tablename         | tableowner          -- after `migrate` as review_migrator
 reviews           | review_owner
 schema_migrations | review_owner

review_runtime: SELECT count(*) FROM reviews → 12 · CREATE TABLE → permission
denied for schema public · ALTER TABLE reviews → must be owner of table reviews
review_migrator: SELECT current_user → review_owner
```

Drift drill, same container: `RESET role`, `INHERIT`, a new migrator password,
the edge re-granted `INHERIT TRUE`, a removed default `DELETE`, a revoked
`INSERT` and an extra `TRUNCATE` were all restored by the next run; runtime
access to `schema_migrations` was revoked by it. A membership granted by
`postgres` (`GRANT review_owner TO review_runtime`) made the run exit 1 with
`permission denied to revoke privileges granted by role "postgres"`, and the
other steps still ran.

## Kind, fresh bring-up

**Kind, fresh bring-up** (2026-10-15, Kubernetes 1.35.8, CNPG 1.30.1,
PostgreSQL 18.6, review `2.6.0`, branch commit `eceab9dd`, DR replica off).
Catalog read as `postgres` on the primary after the Job, the first CronJob run
and review's migrate:

```text
 rolname         | login | inherit | createrole | super | connlimit | rolconfig
 authz_admin     | f     | t       | t          | f     |        -1 |
 db_authz        | t     | t       | f          | f     |         4 |
 review_migrator | t     | f       | f          | f     |        -1 | {role=review_owner}
 review_owner    | f     | t       | f          | f     |        -1 |
 review_runtime  | t     | t       | f          | f     |        -1 |

 role            | member          | grantor     | inh | set | adm
 authz_admin     | db_authz        | postgres    | t   | t   | f
 review_migrator | authz_admin     | authz_admin | t   | t   | f
 review_migrator | authz_admin     | postgres    | f   | f   | t
 review_owner    | authz_admin     | authz_admin | t   | t   | f
 review_owner    | authz_admin     | postgres    | f   | f   | t
 review_owner    | review_migrator | authz_admin | f   | t   | f

 relname           | kind | owner        | relacl
 reviews           | r    | review_owner | {review_owner=arwdDxtm/review_owner,review_runtime=arwd/review_owner}
 reviews_id_seq    | S    | review_owner | {review_owner=rwU/review_owner,review_runtime=rU/review_owner}
 schema_migrations | r    | review_owner | {review_owner=arwdDxtm/review_owner}

 default ACL (review_owner) | S public {review_runtime=rU/review_owner}
                            | f -      {review_owner=X/review_owner}
                            | r public {review_runtime=arwd/review_owner}

 pg_hba_file_rules | 25 host {postgres} {db_authz} scram-sha-256
                   | 26 host {review}   {db_authz} scram-sha-256
```

`schema_migrations` has a lower oid (16667) than `reviews_id_seq` (20553): the
Job created it ten minutes before review's migrate. Gate output on the same
cluster: `db-authz-check.sh` 12/12 PASS, `db-isolation-sweep.sh` 99/99 PASS
(`db_authz` allowed only to `postgres` and `review`), `make e2e GATE=kind`
saga 9/9, smoke 55/55 (K3.7 5/5), staff 59/59, operator 26/26.

Drift drill, same cluster, as `postgres`:

| Injected | Guard / alert | Repair |
|---|---|---|
| `GRANT TRUNCATE ON reviews TO review_runtime` | n/a (not a default ACL) | revoked by the next run |
| `REVOKE DELETE` from the owner's table defaults | `cnpg_pg_default_privileges_drift` 1, `CNPGDefaultPrivilegesDrift` pending | restored |
| `ALTER ROLE review_migrator RESET role` | `cnpg_pg_role_config_drift` 1, `CNPGRoleConfigDrift` pending | `{role=review_owner}` restored |
| migrator → owner re-granted `t/t/f` by `authz_admin` | `cnpg_pg_role_membership_drift` 1, `CNPGRoleMembershipDrift` pending | back to `f/t/f` |
| `GRANT review_owner TO review_runtime` (grantor `postgres`) | the run and the next scheduled run exit 1 (`permission denied to revoke privileges granted by role "postgres"`), grants still applied; `KubeJobFailed` firing after 5 min | revoked by hand, next run Complete |

All three guard metrics read 1 within a minute of the injection and 0 within
a minute of the repair run; `db-authz-check.sh` passed again afterwards.

The first bring-up of this gate failed K3.8: review's migrate ran four
seconds after a CronJob run and the owner's defaults handed the new
`schema_migrations` to the runtime. That is why the Job now creates the table.

## Kind, fresh bring-up for D2

**Kind, fresh bring-up for D2** (2026-10-15, same versions, branch commit
`bb3a3010`, DR replica off). `user`, `shipping` and `notification` on the Job
for roles and pgroles for grants; catalog read as `postgres` after migrate and
seed:

```text
 rolname               | login | inherit | createrole | connlimit | rolconfig
 db_authz              | t     | t       | f          |        10 |
 notification_migrator | t     | f       | f          |        -1 | {role=notification_owner}
 notification_owner    | f     | t       | f          |        -1 |
 notification_runtime  | t     | t       | f          |        -1 |
 vault_rotator         | t     | f       | t          |        -1 |
 (user_* and shipping_* match notification_*)

 role                  | member                | grantor     | inh | set | adm
 notification_owner    | notification_migrator | authz_admin | f   | t   | f
 notification_runtime  | vault_rotator         | postgres    | f   | f   | t
 (plus authz_admin's t/t/f and f/f/t edges on every owner and migrator)

 datname      | owner              | datacl
 platform     | platform           |
 notification | notification_owner | {=Tc/…,notification_owner=CTc/…,notification_migrator=c/…,notification_runtime=c/…}

 relname              | owner              | relacl
 notifications        | notification_owner | {notification_runtime=arwd/…,notification_owner=arwdDxtm/…}
 notifications_id_seq | notification_owner | {notification_runtime=rU/…,notification_owner=rwU/…}
 schema_migrations    | notification_owner | {notification_runtime=arwd/…,notification_owner=arwdDxtm/…}

 default ACL (notification_owner) | S public {notification_runtime=rU/notification_owner}
                                  | f -      {notification_owner=X/notification_owner}
                                  | r public {notification_runtime=arwd/notification_owner}
```

The runtime's CRUD on `schema_migrations` is the accepted PGR-10 gap. OpenBAO's
`openbao-db-config` Job wrote static role `notification-runtime`, which set the
runtime's password through `vault_rotator`; notification served on it. Gate
output: `db-authz-check.sh` 48/48, `db-isolation-sweep.sh` platform-db 105/105
and product-db 36/36, three `PostgresPolicy` Ready with no drift,
`authz applied: roles [review user shipping notification] grants [review]`,
`make e2e GATE=kind` green.

Drift drill, same cluster, as `postgres`:

| Injected | Guard / alert | Repair |
|---|---|---|
| `REVOKE SELECT ON user_profiles FROM user_runtime` | n/a | pgroles, 16 s later |
| `GRANT TRUNCATE ON shipments TO shipping_runtime` | n/a | pgroles, within one 5 min interval |
| `REVOKE DELETE` from `shipping_owner`'s table defaults | `cnpg_pg_default_privileges_drift` 1, `CNPGDefaultPrivilegesDrift` pending | pgroles, same reconcile; guard 0 half a minute later |
| `ALTER ROLE shipping_migrator RESET role` | `cnpg_pg_role_config_drift` 1, `CNPGRoleConfigDrift` pending | the 07:10 CronJob run |
| `GRANT shipping_owner TO shipping_runtime` (grantor `postgres`) | runs exit 1 on `roles/shipping` only (`permission denied to revoke privileges granted by role "postgres"`), the other services still applied; `KubeJobFailed` firing after 5 min | revoked by hand, next run Complete |

## Related

- [Database authorization](https://knowledge-base.duyne.workers.dev/docs/databases/postgresql/authorization/): the roles, who applies them and how drift is detected.
