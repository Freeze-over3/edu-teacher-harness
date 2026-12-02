# ADR-0016 知识库：归属区 × 访问级别 + 过程暂存

- 状态：已实施（2026-11-14）
- 关联：ADR-0013（融合架构）、ADR-0015（四库与投稿）

## 背景

原实现把“受控”同时当作语料（corpus=controlled）和权限档，和公共/校本不在同一维度；
教师个人库在本机、班级/学生资料没有位置；上传/转写/AI 草稿缺少统一暂存生命周期。

## 决策

1. **内容归属区**（zone，决定知识在哪、谁负责）：
   `public` 通用 / `school` 校本 / `class` 班级与学生 / `controlled` 受控（兼容旧数据）。
2. **访问级别**（access_level，决定谁能检索）：
   `public` 公开 / `school` 校内 / `private` 私有 / `controlled` 受控。
   两维正交；受控是逻辑权限视图，检索前由服务端过滤，不靠提示词。
3. **过程暂存区不是第五个库**：用 `status=staging` + `expires_at` 表达，默认不参与检索，
   到期清理；确认后再转 `active` 并进入正式归属区。
4. **许可范围**（license）继续独立：`textbook` / `controlled` / `class` 一律
   `cloud_allowed=false`，`purpose=generation` 时被检索强制过滤，不进入云端 prompt。
5. **证据角色**：检索结果带 `evidence_role`：
   - `constraint`（课标/制度，必须遵守）
   - `reference`（校本/个人案例，可参考）
   - `adaptation`（班级学情，用于差异化）
   工具返回按角色提示引用顺序；Skill 明确“约束优先于参考、参考优先于适配”。
6. **模块检索画像**：`module` 参数（lesson/homework/class-edu/meeting）限定允许的归属区，
   不再让四个模块共享一个全库 Top-K。
7. **教材坐标**：只保留自编编码、单元/课题、知识点、课标对应；不含页码指向，不存正文，
   不登记外部来源链接；引用只指向知识库内文档。

## 兼容

- 旧数据：`zone = corpus`，`access_level` 由 corpus 回填；`class` 落库为 `corpus=controlled` + `zone=class`，
  规避历史 CHECK 约束，不需要重建表。
- 旧的 `corpora` 参数仍接受 public/school/controlled，含义收敛为 zone。

## 后果

- 检索过滤增加 status/有效期/zone/角色判断，返回更多字段；
- 班级/学生知识可检索但不出云，生成只用聚合或教师手动引用片段；
- 后续可平滑替换 DeepTutor backend，检索语义不变。
