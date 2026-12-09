ALTER TABLE homework_exam_imports ADD COLUMN recent_hidden INTEGER NOT NULL DEFAULT 0;

CREATE TABLE homework_history_imports (
    id TEXT PRIMARY KEY, school TEXT NOT NULL, owner TEXT NOT NULL,
    source_id TEXT NOT NULL, source_version TEXT NOT NULL, name TEXT NOT NULL,
    subject TEXT NOT NULL, grade TEXT NOT NULL, document_kind TEXT NOT NULL,
    test_mode INTEGER NOT NULL DEFAULT 0, question_count INTEGER NOT NULL, questions TEXT NOT NULL,
    created_at TEXT, saved INTEGER, duplicates INTEGER, recent_hidden INTEGER NOT NULL DEFAULT 0,
    UNIQUE (school, owner, source_id, source_version)
);
CREATE INDEX idx_homework_history_import_recent ON homework_history_imports(school,owner,recent_hidden,created_at);

-- Only recover an owner's own tagged bank questions if exactly one source matches every stem, answer and score.
-- Old rows contain no import timestamp or outcome counts.
WITH tagged AS (
    SELECT school,owner,subject,grade,stem,answer,question,json_extract(question,'$.source_scope') AS name
    FROM homework_private_questions WHERE json_valid(question) AND COALESCE(json_extract(question,'$.source_scope'),'')!=''
    ORDER BY school,owner,subject,grade,name,CAST(json_extract(question,'$.no') AS INTEGER),stem
), batches AS (
    SELECT school,owner,subject,grade,name,COUNT(*) AS total,json_group_array(json(question)) AS questions
    FROM tagged GROUP BY school,owner,subject,grade,name
), matches AS (
    SELECT b.*,s.id AS source_id,s.document_kind,
        COUNT(*) OVER(PARTITION BY b.school,b.owner,b.subject,b.grade,b.name) AS match_count
    FROM batches b JOIN homework_sets s ON s.scope=b.name AND s.subject=b.subject AND s.test_owner=''
    JOIN org_classes c ON c.id=s.class_id AND c.grade=b.grade
    WHERE json_array_length(s.questions)=b.total AND NOT EXISTS (
        SELECT 1 FROM json_each(b.questions) q WHERE NOT EXISTS (
            SELECT 1 FROM json_each(s.questions) orig
            WHERE json_extract(orig.value,'$.stem')=json_extract(q.value,'$.stem')
              AND json_extract(orig.value,'$.answer')=json_extract(q.value,'$.answer')
              AND COALESCE(json_extract(orig.value,'$.score'),1)=COALESCE(json_extract(q.value,'$.score'),1)
        )
    )
)
INSERT INTO homework_history_imports(id,school,owner,source_id,source_version,name,subject,grade,document_kind,question_count,questions)
SELECT 'history-'||lower(hex(randomblob(16))),school,owner,source_id,'',name,subject,grade,document_kind,total,questions
FROM matches WHERE match_count=1;
