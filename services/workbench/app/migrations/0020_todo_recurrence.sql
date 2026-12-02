-- 日常待办支持重复规则：daily / weekdays / weekly / monthly。
ALTER TABLE workflow_todos ADD COLUMN recurrence TEXT NOT NULL DEFAULT '';
