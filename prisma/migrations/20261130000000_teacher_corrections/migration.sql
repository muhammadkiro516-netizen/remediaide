-- CreateTable
CREATE TABLE "teacher_corrections" (
    "id" TEXT NOT NULL,
    "school_id" TEXT NOT NULL,
    "session_pin_id" TEXT NOT NULL,
    "teacher_id" TEXT NOT NULL,
    "student_id" TEXT NOT NULL,
    "kc_id" TEXT NOT NULL,
    "model_label" TEXT NOT NULL,
    "teacher_label" TEXT NOT NULL,
    "model_conf" DOUBLE PRECISION NOT NULL,
    "model_probs" JSONB,
    "deferred" BOOLEAN NOT NULL DEFAULT false,
    "note" TEXT,
    "created_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "teacher_corrections_pkey" PRIMARY KEY ("id")
);

-- CreateIndex
CREATE INDEX "teacher_corrections_school_id_idx" ON "teacher_corrections"("school_id");

-- CreateIndex
CREATE UNIQUE INDEX "teacher_corrections_session_pin_id_student_id_kc_id_teacher_key" ON "teacher_corrections"("session_pin_id", "student_id", "kc_id", "teacher_id");

-- AddForeignKey
ALTER TABLE "teacher_corrections" ADD CONSTRAINT "teacher_corrections_session_pin_id_fkey" FOREIGN KEY ("session_pin_id") REFERENCES "session_pins"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "teacher_corrections" ADD CONSTRAINT "teacher_corrections_teacher_id_fkey" FOREIGN KEY ("teacher_id") REFERENCES "teachers"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "teacher_corrections" ADD CONSTRAINT "teacher_corrections_student_id_fkey" FOREIGN KEY ("student_id") REFERENCES "students"("id") ON DELETE CASCADE ON UPDATE CASCADE;

