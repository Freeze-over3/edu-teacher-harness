# embedding 服务（services/embedding）

校内中心用它把**公共库**与**校本库**向量化。单独进程：模型加载吃内存、推理吃 CPU，
放进中心进程会拖慢登录、检索与模型网关。

## 协议

```
POST /embed   {"texts": ["…"]}  -> {"vectors": [[…]], "dim": 512, "model": "hashing-v1"}
GET  /api/health                -> {"ok": true, "model": "…", "dim": 512, "mode": "hashing|model"}
```

中心的 `HttpEmbedder` 就是对着这个协议实现的；地址配在中心的 `EDU_EMBEDDING_URL`
（指向 `/embed`），维度配 `EDU_EMBEDDING_DIM`。

## 两种模式

| 模式 | 怎么开 | 说明 |
|---|---|---|
| 哈希（默认） | 什么都不配 | 字符 2/3-gram 特征哈希，512 维；确定性、零依赖，**是字面匹配不是语义检索** |
| 句向量 | `EDU_EMBEDDING_MODEL=BAAI/bge-small-zh-v1.5` + `pip install -e ".[model]"` | sentence-transformers 加载模型；维度以模型为准，需与中心 `EDU_EMBEDDING_DIM` 一致 |

配置了模型但缺依赖时**启动即失败**——不允许悄悄退回哈希，否则学校会以为自己在用语义检索。

## 运行

```bash
cd services/embedding
python -m venv .venv
.venv/bin/pip install -e .            # 接模型时：pip install -e ".[model]"
EDU_EMBEDDING_MODEL=BAAI/bge-small-zh-v1.5 .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8890
```

首次运行句向量模式会下载模型（内网部署请提前把模型缓存放到 `~/.cache/huggingface`，
或改用 `TRANSFORMERS_OFFLINE=1` + 本地模型目录）。

## 接上中心

1. 中心设 `EDU_EMBEDDING_URL=http://127.0.0.1:8890/embed`、`EDU_EMBEDDING_DIM=<模型维度>`；
2. 重启中心（`/api/health` 的 `embedding` 变成 `http-v1`、`semantic: true`）；
3. **必须重建索引**：`POST /api/kb/reindex`（管理员令牌）。旧向量不会参与新检索。

## 测试

```bash
cd services/embedding
.venv/bin/python -m pytest tests -q
```

覆盖：协议字段、向量归一化、确定性、维度跟随配置、批量上限、超长文本截断。
