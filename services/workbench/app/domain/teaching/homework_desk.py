"""全历史统计与需要处理的作业。列表窗口与全班总量独立。"""
from collections import defaultdict


def history(db, scope):
    if not scope:
        return {"classes": [], "tasks": [], "activity": []}
    values = ",".join("(?,?)" for _ in scope)
    rows = db.query(f"""WITH allowed(name, subject) AS (VALUES {values})
        SELECT s.id,s.scope,s.document_kind,s.due_at,c.name class_name,
           (SELECT COUNT(*) FROM homework_receipts r WHERE r.set_id=s.id AND r.status IN ('queued','reading','review')) receipt_pages,
           CASE WHEN s.assigned_at!='' AND julianday(s.due_at) BETWEEN julianday('now') AND julianday('now','+1 day')
             AND EXISTS(SELECT 1 FROM homework_assigned_students a WHERE a.set_id=s.id
               AND NOT EXISTS(SELECT 1 FROM homework_submissions sub WHERE sub.set_id=s.id AND sub.student_id=a.student_id)
               AND NOT EXISTS(SELECT 1 FROM homework_receipts r WHERE r.set_id=s.id AND r.student_id=a.student_id
                   AND r.identity_verified=1 AND r.status NOT IN ('split','discarded'))) THEN 1 ELSE 0 END approaching,
           COUNT(CASE WHEN g.grade_status='submitted' THEN 1 END) pending,
           COUNT(CASE WHEN g.grade_status='graded' THEN 1 END) reviewing,
           COUNT(CASE WHEN g.grade_status='confirmed' AND g.grade_published_at='' THEN 1 END) unpublished,
           COUNT(CASE WHEN g.grade_status='confirmed' THEN 1 END) reviewed,
           SUM(CASE WHEN g.grade_status='confirmed' THEN g.total_score ELSE 0 END) reviewed_score,
           SUM(CASE WHEN g.grade_status='confirmed' THEN g.max_score ELSE 0 END) reviewed_max,
           COUNT(CASE WHEN g.grade_status IN ('confirmed','graded') AND
               strftime('%Y-%m',g.graded_at,'localtime')=strftime('%Y-%m','now','localtime') THEN 1 END) month_graded
        FROM homework_sets s JOIN org_classes c ON c.id=s.class_id LEFT JOIN homework_submissions g ON g.set_id=s.id
        WHERE s.status!='cancelled' AND s.test_owner='' AND (s.document_kind='homework' OR EXISTS(SELECT 1 FROM homework_deliveries d WHERE d.set_id=s.id AND d.status IN ('sent','partial','recorded'))) AND c.deleted_at IS NULL AND EXISTS(SELECT 1 FROM allowed a WHERE a.name=c.name AND (a.subject='' OR a.subject=s.subject))
        GROUP BY s.id ORDER BY s.created_at DESC,s.id DESC""", [v for pair in scope for v in pair])
    totals = defaultdict(lambda: defaultdict(int))
    tasks = []
    for row in rows:
        bucket = totals[row["class_name"]]
        for field in ("approaching","pending","reviewing","unpublished","reviewed","reviewed_score","reviewed_max","month_graded"):
            bucket[field] += row[field]
        if any(row[k] for k in ("receipt_pages","pending","reviewing","unpublished","approaching")):
            tasks.append(row)
    activity = db.query(f"""WITH allowed(name,subject) AS (VALUES {values}),
        visible AS (SELECT s.id,s.scope,s.assigned_at,c.name class_name FROM homework_sets s JOIN org_classes c ON c.id=s.class_id
                    WHERE s.status!='cancelled' AND s.test_owner='' AND (s.document_kind='homework' OR EXISTS(SELECT 1 FROM homework_deliveries d WHERE d.set_id=s.id AND d.status IN ('sent','partial','recorded'))) AND c.deleted_at IS NULL AND EXISTS(SELECT 1 FROM allowed a WHERE a.name=c.name AND (a.subject='' OR a.subject=s.subject))),
        received AS (SELECT set_id,student_id,submitted_at at FROM homework_submissions
                     UNION ALL SELECT set_id,student_id,received_at at FROM homework_receipts WHERE identity_verified=1 AND status NOT IN ('discarded','split','returned')),
        changes AS (SELECT v.id,v.scope,v.class_name,MIN(r.at) at,COALESCE(st.name,'学生') student,'received' kind
                    FROM visible v JOIN received r ON r.set_id=v.id LEFT JOIN class_edu_students st ON st.id=r.student_id
                    GROUP BY v.id,r.student_id
                    UNION ALL SELECT v.id,v.scope,v.class_name,MAX(g.graded_at),'','graded' FROM visible v
                    JOIN homework_submissions g ON g.set_id=v.id GROUP BY v.id
                    HAVING COUNT(CASE WHEN g.grade_status='submitted' THEN 1 END)=0)
        SELECT id,scope,class_name,at,student,kind FROM
            (SELECT changes.*, ROW_NUMBER() OVER (PARTITION BY id ORDER BY at DESC,kind='graded' DESC) AS position FROM changes WHERE at!='')
        WHERE position=1 ORDER BY at DESC,id DESC""", [v for pair in scope for v in pair])
    return {"classes":[{"class_name":name, **counts} for name,counts in totals.items()], "tasks":tasks,"activity":activity}
