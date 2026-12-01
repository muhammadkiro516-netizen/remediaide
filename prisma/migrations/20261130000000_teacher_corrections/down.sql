-- Rollback for 20261130000000_teacher_corrections (D-36). Prisma has no automatic down migrations:
--   psql "$DIRECT_URL" -f prisma/migrations/20261130000000_teacher_corrections/down.sql
-- Drops only the new table and forgets the migration record, so `prisma migrate deploy` can apply it again later.
-- No existing table or row is touched.
BEGIN;
DROP TABLE IF EXISTS "teacher_corrections";
DELETE FROM "_prisma_migrations" WHERE "migration_name" = '20261130000000_teacher_corrections';
COMMIT;
