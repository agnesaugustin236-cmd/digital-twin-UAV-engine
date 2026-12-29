-- Migration 002. Database-level guards so history cannot be rewritten,
-- even by a bug in application code.

-- Append-only tables: no UPDATE, no DELETE.
CREATE TRIGGER IF NOT EXISTS audit_log_no_update BEFORE UPDATE ON audit_log
BEGIN SELECT RAISE(ABORT, 'audit_log is append-only'); END;
CREATE TRIGGER IF NOT EXISTS audit_log_no_delete BEFORE DELETE ON audit_log
BEGIN SELECT RAISE(ABORT, 'audit_log is append-only'); END;

CREATE TRIGGER IF NOT EXISTS role_history_no_update BEFORE UPDATE ON role_history
BEGIN SELECT RAISE(ABORT, 'role_history is append-only'); END;
CREATE TRIGGER IF NOT EXISTS role_history_no_delete BEFORE DELETE ON role_history
BEGIN SELECT RAISE(ABORT, 'role_history is append-only'); END;

CREATE TRIGGER IF NOT EXISTS task_history_no_update BEFORE UPDATE ON task_history
BEGIN SELECT RAISE(ABORT, 'task_history is append-only'); END;
CREATE TRIGGER IF NOT EXISTS task_history_no_delete BEFORE DELETE ON task_history
BEGIN SELECT RAISE(ABORT, 'task_history is append-only'); END;

CREATE TRIGGER IF NOT EXISTS submissions_no_update BEFORE UPDATE ON inspection_submissions
BEGIN SELECT RAISE(ABORT, 'inspection_submissions is append-only'); END;
CREATE TRIGGER IF NOT EXISTS submissions_no_delete BEFORE DELETE ON inspection_submissions
BEGIN SELECT RAISE(ABORT, 'inspection_submissions is append-only'); END;

CREATE TRIGGER IF NOT EXISTS reviews_no_update BEFORE UPDATE ON submission_reviews
BEGIN SELECT RAISE(ABORT, 'submission_reviews is append-only'); END;
CREATE TRIGGER IF NOT EXISTS reviews_no_delete BEFORE DELETE ON submission_reviews
BEGIN SELECT RAISE(ABORT, 'submission_reviews is append-only'); END;

CREATE TRIGGER IF NOT EXISTS observations_no_update BEFORE UPDATE ON observations
BEGIN SELECT RAISE(ABORT, 'observations is append-only'); END;
CREATE TRIGGER IF NOT EXISTS observations_no_delete BEFORE DELETE ON observations
BEGIN SELECT RAISE(ABORT, 'observations is append-only'); END;

CREATE TRIGGER IF NOT EXISTS escalation_history_no_update BEFORE UPDATE ON escalation_history
BEGIN SELECT RAISE(ABORT, 'escalation_history is append-only'); END;
CREATE TRIGGER IF NOT EXISTS escalation_history_no_delete BEFORE DELETE ON escalation_history
BEGIN SELECT RAISE(ABORT, 'escalation_history is append-only'); END;

CREATE TRIGGER IF NOT EXISTS settings_history_no_update BEFORE UPDATE ON settings_history
BEGIN SELECT RAISE(ABORT, 'settings_history is append-only'); END;
CREATE TRIGGER IF NOT EXISTS settings_history_no_delete BEFORE DELETE ON settings_history
BEGIN SELECT RAISE(ABORT, 'settings_history is append-only'); END;

-- Evidence: only the one-time link to its submission may be set.
CREATE TRIGGER IF NOT EXISTS evidence_guard_update BEFORE UPDATE ON evidence
WHEN OLD.submission_id IS NOT NULL
  OR NEW.task_id IS NOT OLD.task_id
  OR NEW.uploaded_by IS NOT OLD.uploaded_by
  OR NEW.uploaded_at IS NOT OLD.uploaded_at
  OR NEW.sha256 IS NOT OLD.sha256
  OR NEW.stored_name IS NOT OLD.stored_name
  OR NEW.size_bytes IS NOT OLD.size_bytes
BEGIN SELECT RAISE(ABORT, 'evidence records are immutable'); END;
CREATE TRIGGER IF NOT EXISTS evidence_no_delete BEFORE DELETE ON evidence
BEGIN SELECT RAISE(ABORT, 'evidence records are immutable'); END;

-- Core records are deactivated / revoked / cancelled, never deleted.
CREATE TRIGGER IF NOT EXISTS users_no_delete BEFORE DELETE ON users
BEGIN SELECT RAISE(ABORT, 'users are disabled, not deleted'); END;
CREATE TRIGGER IF NOT EXISTS assignments_no_delete BEFORE DELETE ON assignments
BEGIN SELECT RAISE(ABORT, 'assignments are revoked, not deleted'); END;
CREATE TRIGGER IF NOT EXISTS tasks_no_delete BEFORE DELETE ON maintenance_tasks
BEGIN SELECT RAISE(ABORT, 'tasks are cancelled, not deleted'); END;
CREATE TRIGGER IF NOT EXISTS escalations_no_delete BEFORE DELETE ON escalations
BEGIN SELECT RAISE(ABORT, 'escalations are closed, not deleted'); END;
CREATE TRIGGER IF NOT EXISTS uavs_no_delete BEFORE DELETE ON uavs
BEGIN SELECT RAISE(ABORT, 'UAVs are retired, not deleted'); END;
CREATE TRIGGER IF NOT EXISTS engines_no_delete BEFORE DELETE ON engines
BEGIN SELECT RAISE(ABORT, 'engines are retired, not deleted'); END;
CREATE TRIGGER IF NOT EXISTS missions_no_delete BEFORE DELETE ON missions
BEGIN SELECT RAISE(ABORT, 'missions are cancelled, not deleted'); END;
