# 铜尺 · 共用螺距规混装归还

青槐共享工坊有六个加工工位，各班轮用成盒的螺距规。工位管理员按领用单发出整盒，归还人有时只带回一袋混放的齿片。原先要照着打印过的公称螺距表手填三个槽号，1280 μm 附近的读数很难凭肉眼区分，手写见证容易遗失，漏放一片也常等到下一班领用才发现。铜尺 API 把槽位台账、纸袋交接记录、校准券、复量和刻印见证连起来。下游管理员按归位清单核销领用。

## 启动

```sh
cp .env.example .env
docker compose up -d --build --wait
curl -fsS http://127.0.0.1:18376/health
docker compose exec -T backend python -m scripts.seed_demo
```

HTTP 网关在 `127.0.0.1:18376`，API 在 `127.0.0.1:19376`，本机数据库端口是 `17876`。接口清单在 `/openapi.json`，登录端点为 `POST /auth/login`。五个容器运行 Nginx 网关、FastAPI、Python worker、PostgreSQL 和 Redis。数据库存放领用、模型结果与任务，Redis 支持 worker 健康状态。

| 账号 | 演示密码 | 职责 |
|---|---|---|
| operator | `operator-hexin-demo` | 发放量规盒、接收归还袋、录入复量、归位并核销 |
| admin | `admin-hexin-demo` | 登记槽位、补录参考券、对混装齿片做第二次刻印确认 |
| viewer | `viewer-hexin-demo` | 查看盒台账、归位证据与历史领用单 |

可在 `.env` 设置三个宿主端口、`DB_PASSWORD`、`JWT_SECRET` 和 `SEED_DEMO`。关闭演示数据后，应用适用于已配置账户的运行环境。启动 seed 只补缺失的数据，保留已有记录。停止服务运行 `docker compose down`。

## 11 月 29 日交接

1. 08:20，榫合工位按 `WO-FIX-27` 领出 `GC-MIX`。台账固定三个槽位，盒内量规公称螺距为 1250、1300、1500 μm。
2. 10:20，操作员接收同号纸袋。先录入混装件 `PK-01` 的 1274、1275、1276 μm 三次读数，再录入刻印清楚的 `PK-02`。
3. 10:22，试封袋因 2 件少于 3 槽被拒。操作员找到 `PK-03`，补登记 1497、1500、1502 μm，三件封袋后开始分选。
4. 10:24，worker 保存每件对三个槽位的后验概率。前两个近邻槽位对 `PK-01` 的解释力接近，进入刻印见证。
5. 10:27，操作员将其余两件归位。核销接口显示仍空缺的 `B-130`。
6. 10:33，操作员登记 `PK-01` 的刻印 `TS-4K2`。管理员先录错了 `TS-4K1`，系统拒绝后等候复读。
7. 10:36，管理员独立读到 `TS-4K2` 并确认，齿片归入 `B-130`，整盒可核销并发给下一班。
8. 13:20，另一盒 `GC-SHORT` 因缺少第二槽参考券进入校准等待。管理员补录读数后，原袋继续分选。

## 业务接口和模型

- `/cases/{code}` 查看校准数量、刻印和占用。管理员可以登记新槽和追加参考读数，领用中的盒保持槽位清单。
- `/loans` 发放盒。一份领用单冻结该次的槽位清单，同盒有未结领用时无法发下一单。
- `/loans/{id}/receive` 和 `/loans/{id}/pieces` 记录纸袋、临时件号、刻印和测量复值。`/loans/{id}/seal` 要求候选件数等于已发槽数并冻结读数。
- `/loans/{id}/pieces/{piece_id}/seat` 归位高置信件。存在差异时用 `/inspect` 提议、`/confirm` 复读。每槽只能登记一件。
- `/loans/{id}/restock` 对齐所有槽号后释放占用。领用详情保留模型摘要、分项后验、归位和见证记录。
- `/loans/{id}/bench/reserve` 为本袋本班排定唯一的复量台位，`GET /loans/{id}/bench` 查询排定件；并发与重试均幂等。

模型对每个槽各取最近 24 张参考券做一维高斯核密度（KDE），全部槽共用一个由合并样本按 Silverman 法则得到的带宽，并按**等槽先验**归一化后验。重复录入的校准券只是重复测量证据，不再抬高该槽的归属先验——早期 GaussianMixture 实现让 EM 把券数学成分量权重，某槽多录两套重复券后，对称中点件的后验会被推向券多的一侧（约 75%），与事实不符。等先验共带宽 KDE 下，两槽公称值正中的读数恒为 50/50（允许 49%–51% 的落地区间）。每槽少于 8 张校准券、最小槽距小于 20 μm 或参考券偏离公称中心会阻断分选。用返还件复量中位数算后验概率，最高概率低于 90%、偏离公称螺距超过 20 μm、复量极差超过 30 μm 或刻印不合都会触发见证。后验向量及基于校准券数据的 SHA-256 随分选保留。模拟数据不作为量规检定凭证。

### 复量台位排产

每个归还纸袋（一份领用单）每个班次只有一个复量台位。分选后被挂起的齿片由 `POST /loans/{id}/bench/reserve` 裁决，规则按顺序为：下一班等着领用的急件（录入齿片时 `urgent=true`）优先 → 模型置信度高者优先 → 件号升序兜底，保证结果确定可重放。`bench_reservations` 上的 `(loan_id, shift_key)` 唯一约束配合事务级咨询锁，使同袋同班的并发提交只占一个台位；已存在的预约原样返回，因此回执中断后重试不会改换齿片，另一件继续等下一班，且已排过台位的件不会在后续班次再次入选。默认班次按 UTC 三班制（8 小时一班）生成，也可在请求体显式传 `shift_key`。纯裁决逻辑在 `domain/bench.py::plan_shift`，不依赖数据库，24 袋整批“分选 + 逐单排产”实测在数毫秒内完成（预算 200 ms，见 `tests/test_batch_performance.py`）。

领用状态在 `backend/domain/contracts.py` 与 `migrations/020_case_loans.sql` 定义，归还件状态在 `030_sorted_pieces.sql` 定义并由 `domain/sorting.py`、`domain/seating.py` 和 `domain/witnesses.py` 更新；复量台位预约在 `050_bench_reservations.sql` 定义并由 `domain/bench.py` 更新。角色由 `001_core.sql` 约束，通过路由依赖校验。

## 本地开发

依赖清单在 `backend/requirements.txt`。配置 PostgreSQL 与 Redis，进入 `backend/` 分别运行 `uvicorn main:app` 和 `python -m core.queue_worker`。认证、访问日志、数据库迁移与任务队列属于 `core/`。盒台账、领用、密度拟合及见证属于 `domain/`。许可见 `LICENSE`。

测试不依赖外部服务，统计性质、台位裁决和 24 袋性能基准均用内存假连接运行：

```sh
cd backend
python -m unittest discover -s tests -v
```
