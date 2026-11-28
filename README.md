# 非遗手工艺传承工作台

手工艺传承人、学徒和技艺保护专员共同管理技艺图谱、传承档案与作品认证，确保每一项非遗技艺有完整的师徒传承与作品记录。

这是一个前后端分离的管理平台：前端 Vue 3 + Vite + TypeScript，后端 FastAPI（Python）。
两边各自独立启动，前端 dev server 已关掉自动打开页面，启动后按终端打印的地址手工打开。

## 目录结构

```text
.
├── frontend/                 Vue 3 + Vite + TypeScript 前端
│   ├── src/views/WorkbenchView.vue|tsx  全部模块共享工作台
│   ├── src/data/modules.ts              18个业务模块配置
│   ├── src/api/              统一请求封装
│   └── vite.config.ts        dev server 配置（open: false）
├── backend/                  FastAPI（Python） 后端
│   ├── app/routers/resource.py  通用查询/导出/登记/动作接口
│   ├── app/routers/clip_loan.py 片段借阅权限接口（/api/clips）
│   ├── app/services/<key>.py    每个模块独立领域逻辑
│   ├── app/services/clip_loan.py 片段借用、播放回执与教材隔离
│   ├── app/services/base.py     共享服务骨架
│   ├── app/clip_store.py     片段/借阅凭证/回执台账
│   └── app/store.py          内存数据仓库与示例数据
├── .gitignore
└── docker-compose.yml
```

## 启动

### 后端

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./run.sh
```

健康检查：`curl http://127.0.0.1:8000/api/health`

### 前端

```bash
cd frontend
npm ci
npm run dev
```

前端默认监听 `http://127.0.0.1:5173/`，dev server 不会自动打开浏览器，
需要自己访问。`/api` 由 vite 代理到后端 `http://127.0.0.1:8000`。

## 业务模块

| 模块 | 目录 | 业务对象 | 主要字段 |
| --- | --- | --- | --- |
| 技艺分类 | `craft_category` | 技艺门类 | 门类名称、所属级别、申报批次 |
| 传承人档案 | `artisan` | 传承人 | 姓名、技艺方向、传承谱系 |
| 学徒培养 | `apprentice` | 学徒 | 学徒姓名、拜师日期、学习阶段 |
| 技艺图谱 | `skill_card` | 技艺卡片 | 技艺名称、工艺流程、核心原料 |
| 原材料管理 | `raw_material` | 原料批次 | 原料名称、产地来源、采购日期 |
| 工具器械 | `tooling` | 工具 | 工具名称、制作材质、维护周期 |
| 传习所管理 | `workshop` | 传习所 | 场所名称、所在地区、容纳人数 |
| 培训方案 | `training_plan` | 培训计划 | 课程名称、授课师傅、培训周期 |
| 作品创作 | `creation_work` | 作品 | 作品名称、所用技艺、创作周期 |
| 作品认证 | `authentication` | 认证 | 认证类型、评审专家、认证日期 |
| 展览策划 | `exhibition` | 展览活动 | 展览主题、展出地点、展期起止 |
| 资助经费 | `grant_fund` | 经费申请 | 申请项目、资助来源、获批金额 |
| 田野调查 | `field_survey` | 调查记录 | 调查地点、调查日期、访谈对象 |
| 数字化采集 | `digitization` | 数字资源 | 资源类型、采集设备、分辨率规格 |
| 出版成果 | `publication` | 出版物 | 出版物名称、编著者、出版社 |
| 知识产权 | `ip_right` | 权属登记 | 权利类型、权利人、登记日期 |
| 传承评估 | `evaluation` | 评估报告 | 评估对象、评估周期、评分结果 |
| 濒危抢救 | `emer_rescue` | 抢救项目 | 濒危等级、抢救方案、实施团队 |

## 片段借阅权限

数字化采集除了设备、规格与入库动作，还把口述录音拆成带播放范围的片段：
`本班现场`（禁公开，只准原授权班次封闭课堂播放）和 `公开`（工序解说，可进公开版教材）。
技艺图谱不再直接把媒体交给课程，而是按“教学片段借阅凭证”向具体课次发放可播放段落，
每次实际投放都登记播放回执。相关接口在 `/api/clips`：

| 场景 | 接口 |
| --- | --- |
| 查看某资源/技艺拆出的片段 | `GET /api/clips?digitization_id=1` |
| 登记片段与播放范围 | `POST /api/clips` |
| 新建/受理/结束借阅凭证 | `POST /api/clips/loans`、`/loans/{loan_no}/accept`、`/loans/{loan_no}/end` |
| 技艺图谱按凭证发放片段 | `POST /api/clips/loans/{loan_no}/issue` |
| 资料员更正限阅主持教员 | `POST /api/clips/loans/{loan_no}/reassign` |
| 提交播放申请 / 设备起播 | `POST /api/clips/loans/{loan_no}/requests`、`.../requests/{request_no}/start` |
| 直接播放并写回执 | `POST /api/clips/loans/{loan_no}/play` |
| 改派与播放同时到达 | `POST /api/clips/loans/{loan_no}/concurrent` |
| 公开版教材（自动剔除限阅段） | `GET /api/clips/loans/{loan_no}/public-textbook` |
| 原授权班次独立查阅限阅段 | `POST /api/clips/loans/{loan_no}/review` |
| 回执核对 / 重新打开回执 | `GET /api/clips/receipts`、`GET /api/clips/receipts/{receipt_no}` |
| 按课次核对当时许可范围 | `GET /api/clips/loans/{loan_no}/verification` |

权限规则：

- 教员只能用本班借阅凭证播放；外班即使持有原借阅号也会被 `OUT_OF_CLASS` 明确拒绝。
- 限阅片段只能由当前的限阅主持教员现场播放；资料员改派后，原教员未起播的申请作废，
  但其公开片段权限保留。
- 公开教材只收 `公开` 片段，限阅段以 `CLOSED_IN_PUBLIC_TEXTBOOK` 拒绝，并只供原授权班次查阅。
- 回执冻结播放当时的片段号、允许片段清单和许可范围，结课或改派后重新打开仍可核对。

## 约定

- 全部模块共享`frontend/src/views/WorkbenchView.vue|tsx`和一套资源路由。
- 每个模块仍保留独立`backend/app/services/<模块>.py`；纯前端保留
  `frontend/src/domain/<模块>.ts`，用于承载真实业务差异并维持36题位容量。
- 列表接口统一返回 `{ items, total, page, size }`，动作接口统一返回 `{ ok, message }`。
- 状态流转只允许在 `app/services` 里改，路由层不做业务判断。

领域：应用开发
子方向：web前端
