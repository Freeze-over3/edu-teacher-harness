-- 版权合规收口：教材坐标不再提供页码指向，引用也不允许外部来源链接。
--
-- - textbook_points 去掉 page_ref（页码随教材版本变化，且属于版权内容边界）；
-- - kb_documents 去掉 source_url（引用只允许指向学校知识库内的文档，不登记外部 URL）；
-- - 清掉预置坐标里与页码相关的备注。

ALTER TABLE textbook_points DROP COLUMN page_ref;
ALTER TABLE kb_documents DROP COLUMN source_url;

UPDATE textbook_points SET note = '' WHERE note LIKE '%页码%';
