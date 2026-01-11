ALTER TABLE "users" ALTER COLUMN "is_public" SET DEFAULT FALSE;
UPDATE "users" SET "is_public" = FALSE WHERE "is_public" IS TRUE;