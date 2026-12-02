# 教师工作台 DSH 复用审计

> 审计日期：2026-11-29
> 范围：`packages/client-education/lib/client.js`、`services/workbench`、`services/center`、`packages/composition/bridge`
> 目标：已用 DSH 成熟能力的继续保留；能复用 DSH 的不要自研平行实现；领域 API 保留但保持薄。

## 一、已经正确复用 DSH 的部分

| 能力 | 当前实现 | 结论 |
|---|---|---|
| 文件类型图标/大小 | `FileTypeIcon`、`fileSizeText` | 已复用 |
| 右键菜单 | `services.contextMenus` + `contextMenu.icon` | 已复用 |
| 打开本地文件/文件夹 | `session.openWorkspacePath` | 已复用 |
| 会话创建/绑定 | `services.sessions`、`services.uiWorkspace` | 已复用 |
| 侧栏/主页面插槽 | `ctx.slots.inject` | 已复用 |
| 品牌区/侧栏布局 | DSH sidebar slot + 自有 CSS | 基本复用 |
| 文件动作保存 | `services.fileActions.save`（部分路径） | 部分复用 |

这些不应再改成自定义实现。

## 二、仍然自研/重复的部分

### 1. Office/PDF 预览：重复了 DSH 的 office-to-pdf 和文档预览

现状：

- `services/workbench/app/domain/lesson_prep/preview_pdf.py`
- 依赖 `packages/composition/node_modules/@deepseek-ai/libreoffice-kit-win32-x64`
- 后端缓存 PDF、逐页转 PNG
- 前端自定义 `edu-preview-modal` 和 iframe

DSH 已有：

- `packages/document/office-to-pdf`
  - `remote.officeToPdf.render`
  - 完整的 docx/pptx/xlsx/ppt 转换、缓存、超时、字体缺失处理
- `packages/client/ui-sidebar-documentpreview/office`
  - 右侧文档预览 tab
  - 转换、分页、PDF 展示、错误处理

问题：

- 重复实现转换、缓存、分页
- 安装包多约 182MB LibreOffice kit
- 与 DSH 的预览行为不一致

结论：

**应改为 DSH 的 officeToPdf + document preview，删除本地 preview_pdf 和 LibreOffice kit。**

### 2. 文档阅读弹窗：重复了 DSH document preview

现状：

- `client.js` 的 `openReader` 自建 `edu-preview-modal`
- 自己处理加载、错误、正文、只读

DSH 已有：

- `documentPreviews` 注册表
- `sidebarRightTabs` 右侧预览
- `pdf/image/office/text/markdown` 类型
- 标准错误与分页

结论：

- 资源/文档预览应打开 DSH 右侧 document preview
- 自建弹窗只保留教育业务特有内容（如教案备注、页级备注）
- 不应再为通用文件预览写一套加载/错误 UI

### 3. 文件上传：自定义 base64 接口重复了传输层

现状：

- `ImportFileIn { filename, data(base64) }`
- `POST /edu/api/knowledge/import-file`
- 前端 FileReader → base64 → 本机服务

DSH 已有：

- `packages/client/file-upload`
- `services.fileUpload.upload/uploadImage`
- 后台 Worker、进度、取消、Session 归属

限制：

- DSH fileUpload 把文件放到 Session staging，中心服务器不能直接读
- 教师工作台是独立 Python 服务，中心需要原始字节

结论：

- **保留领域接口** `/edu/api/knowledge/import-file`，因为中心需要字节
- 但传输层可复用 DSH fileUpload 的 Worker/进度/取消能力，或至少不要在前端重复实现大文件进度逻辑
- 当前 base64 只适合 20MB 以内，属于已知折中

### 4. 个人库解析：本机与中心两套解析器

现状：

- `services/workbench/app/domain/teaching/document_import.py`
- `services/center/app/domain/personal_ingest.py`
- 两套 PDF/DOCX/PPTX/XLSX 解析代码

已做调整：

- 个人库优先调用中心解析
- 中心成功时不再先跑本机解析
- 本机解析仅作为中心不可用/旧中心/去重时的回退

剩余问题：

- 两套解析器仍在维护
- 最终应只保留一套“归一化文档”契约
- 长期应由 DeepTutor/中心解析，本机只保留 txt/md 回退

结论：

**继续收敛到中心解析；本机解析只做离线兜底，不扩展新格式。**

### 5. 中心个人索引：重复了 DeepTutor 的解析/向量/检索

现状：

- `services/center/app/domain/personal_ingest.py`
- 自己解析、切块、embedding、余弦检索、个人库表

DSH/中心已有：

- DeepTutor `deeptutor-parsing`、`pymupdf4llm`、`liteparse`
- `deeptutor kb add/search`
- 中心 `DeepTutorBackend` / `deeptutor_shim`
- BGE 中文 embedding

限制：

- DeepTutor 不鉴权，个人库必须由中心二次过滤
- 跨教师不能共享 KB/解析结果
- DeepTutor 会保存分块正文，和“个人库只临时处理”有冲突

结论：

- 短期保留中心 personal 索引，因为按教师隔离和清理策略更直接
- 中期应把解析交给 DeepTutor，中心只做：
  - teacher_id 过滤
  - 临时文件生命周期
  - locator 映射
- 不应继续扩展 personal_ingest 的解析器；新增格式优先 DeepTutor

### 6. Bridge 白名单：必要的薄适配，不应继续膨胀

现状：

- `packages/composition/bridge/index.js` 维护 `/api/knowledge/...` 等白名单

结论：

- 这是 DSH 前端到 Python workbench 的必要适配层，不是重复造 DSH API
- 保持薄：只做路由白名单和错误翻译，不承载业务
- 新业务接口优先走 workbench 现有 `/edu/api/*`，不要再开第二套网关

## 三、建议的重构顺序

### P0：预览改用 DSH

- 前端接入 `remote.officeToPdf` / document preview
- 删除 `preview_pdf.py`、PDF/PNG 预览缓存
- 移除 `libreoffice-kit-win32-x64` 约 182MB
- 保留教育业务特有的页级备注，但挂在 DSH 预览 tab 上

收益：

- 安装包明显缩小
- 转换/缓存/字体错误处理复用 DSH
- 与 DSH 其他文件的预览一致

风险：

- 需要把 workbench 文件路径转成 DSH session file path
- 需要验证 DSH 预览在 Tauri/WebView 下可用
- 需保留离线兜底或明确无 DSH 时不可预览

### P1：文档阅读统一到 document preview

- 资源中心、教案附件、课件文件统一打开 DSH 右侧预览
- 自建 `openReader` 只保留业务元数据/备注
- 文件动作统一 `fileActions`

### P1：上传传输层复用

- 保留领域接口，但前端使用 DSH fileUpload 的进度/取消/Worker
- 或至少抽出通用上传组件，避免每个页面重复 FileReader

### P2：解析收敛

- 本机只保留 txt/md 离线解析
- PDF/DOCX/PPTX/XLSX/图片统一中心/DeepTutor
- 移除重复解析器

## 四、本次已执行的复用调整

- 个人库导入改为**中心解析优先**
- 中心成功时不再先跑本机解析
- 本机解析只作为回退
- 新增图片/扫描件转发中心 VLM 的路径

## 五、结论

- DSH 的图标、菜单、打开路径、会话、插槽已经复用
- 最大重复是 **Office/PDF 预览**，已改成 DSH officeToPdf；完整 document preview 仍受 Session surface 限制
- 文件上传是领域接口，保留但应复用 DSH 传输能力
- 解析器应继续收敛，不要在本机和中心各扩一套
- Bridge 是必要的薄适配，不是应该消灭的自研接口

## 六、DSH 预览接入实测与阻塞

已尝试在插件内直接调用：

```text
services.sidebarRight.openResource(
  "dsh-resource://file/session/<sessionId>/<relativePath>"
)
```

实测结果：

- 教育业务页面（`main` slot 页面）没有挂载 Rightbar session surface
- `services.sidebarRight.mounted.getSnapshot()` 为空
- `openResource` 需要当前 Session surface 才能定位目标 pane
- 因此当前只能回退到自建 `edu-preview-modal`

这说明：

```text
education 页面 ≠ conversation 页面
DSH document preview 目前是 Session surface 的一部分
```

不能只在业务页面调用 `openResource` 就打开预览。

### 可行改法

1. **修改 DSH `ui-sidebar-right`**：
   - 让 `openResource` 支持显式传入 sessionId，即使当前主页面不是 conversation
   - 或在 Rightbar 外提供一个全局预览 host
2. **修改 `ui-sidebar-documentpreview`**：
   - 提供不依赖当前 session surface 的 `openFilePreview(path, sessionId)` 服务
3. **业务侧只调用这个新服务**，不再自建 PDF 转换和预览弹窗

这是下一阶段的 DSH 源码级改动，不能再靠业务侧猜资源地址。

### 当前结论

- 预览复用方向正确，但当前 DSH 公共 API 不支持“非 conversation 主页面”打开 document preview
- 需要微调 DSH，不应继续在业务侧堆自定义预览

## 七、officeToPdf 预览尝试（已弃用）

已验证并落地：

```text
教案/课件“预览”
  → 取文件绝对路径
  → services.remote.officeToPdf.render(sessionId, absolutePath, "foreground", signal)
  → 返回 RenderedDocumentBytes（value.data）
  → Blob PDF
  → 现有预览弹窗 iframe 展示
```

关键结论：

- `officeToPdf.render` 支持绝对路径，不要求文件位于当前 Session cwd
- 因此不需要修改 DSH 源码，也不需要挂载 Rightbar session surface
- 预览转换入口已从工作台自建链路切到 DSH `officeToPdf`；底层仍由 DSH 依赖的 LibreOffice kit 完成

已删除：

- 教案文件 `/files/{id}/preview/pdf`
- 教案预览的 `/files/{id}/pdf`
- 前端对应回退调用

仍保留：

- `libreoffice-kit` 仍被作业预览和六维报告 Word 生成使用，不在本次“教案预览”链路
- DSH 完整 document preview 右侧栏在非 conversation 页面仍不可直接打开；当前用 officeToPdf + 业务弹窗承载 PDF 展示

后续若要完全移除 LibreOffice kit，需要把作业预览和六维报告生成也改掉，属于独立重构。

## 八、最终决策（方案 1）

已确认 `@deepseek-ai/libreoffice-kit` 不是教师工作台额外依赖，而是 DSH `office-to-pdf` 的运行时依赖：

```text
packages/document/office-to-pdf/package.json
  dependencies:
    "@deepseek-ai/libreoffice-kit": "^0.1.5"
```

因此最终决策：

- 保留 LibreOffice kit，不再尝试移除
- 教师端文件预览统一走 DSH `officeToPdf`
- 工作台不再新增自建预览转换入口
- 保留 PPTX 页面编辑页图、作业/报告分页、六维报告生成
- 包体不再以“删除 kit”为目标；这些功能与 DSH 预览共用同一个依赖

当前包体：

```text
安装后：766.59 MiB
portable zip：241 MiB
```

## 九、预览双模式尝试（已弃用）

为保留原“逐块修改意见”，预览改为双模式：

```text
默认：逐页图片 + 勾选页面 + 修改意见 + 提交修改
按钮：DSH 快速查看 → officeToPdf 生成 PDF iframe
按钮：逐块修改意见 → 回到逐页图片模式
```

因此：

- 逐块修改意见、页级勾选、备注提交功能恢复并保留
- DSH `officeToPdf` 作为快速整篇预览能力保留
- 两套视图共享同一个预览弹窗，不删除业务功能

## 十、最终调整（用户决策）

用户明确：

- 不用 DSH 快速查看
- 必要自研内容不必强行接 DSH
- 优化目标是稳定性，优先成熟现有方案

因此最终方案：

```text
教案/课件预览
  → 保留工作台原有逐页图片预览
  → 保留逐页勾选、修改意见、提交修改
  → 不调用 DSH officeToPdf
  → 不提供 DSH 快速查看按钮
```

DSH 复用范围回到：

- 文件图标、大小
- 右键菜单
- 打开本地文件/文件夹
- 会话、侧栏插槽
- 文件保存动作

结论：

- 预览以稳定和功能完整优先
- 不再为了“融合 DSH”替换成熟的自研预览
- 必要的自研接口继续保留
