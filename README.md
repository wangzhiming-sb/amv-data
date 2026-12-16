# 0AMV 每日自动计算

用公开行情数据按“逐股活跃筹码池”公式每天计算指南针 0AMV（活跃市值）的近似值，并输出一个小小的 `amv.json` 供手机读取。

## 文件

- `amv_daily.py`：抓取全市场日线（新浪）、计算 0AMV、写 `amv.json`
- `codes.txt`：A 股代码列表（5223 只）
- `.github/workflows/amv.yml`：GitHub Actions 定时任务（北京时间周一至周五 16:30）
- `amv.json`：每天生成（最近 40 个交易日的 0AMV 值）

## 公式

```
f[i,t] = 换手率 + (12/13) × (1 - 换手率) × f[i,t-1]
V[i,t] = 收盘价 × 流通股本 × f[i,t]
0AMV[t] = Σ V[i,t]
```

初始池取前 32 个交易日换手率的中位数。
本实现与 GitHub 上的真实 0AMV 日线（`li-fujian/a-trend-data`）对比：
日涨跌幅 MAE **0.0107 个百分点**，方向 100% 一致，MA10 上下判断 100% 一致。

## 使用步骤

1. 在 GitHub 新建一个 **public** 仓库（例如 `amv-data`）；
2. 把本目录所有文件（含 `.github/workflows/amv.yml`）上传到仓库根目录；
3. 仓库 **Settings → Actions → General → Workflow permissions** 选 **Read and write permissions**，保存；
4. 仓库 **Actions** 页 → `update-0amv` → **Run workflow** 手动跑一次；
5. 约 5-10 分钟后，仓库根目录出现 `amv.json`；
6. 手机访问地址（两种）：
   - `https://raw.githubusercontent.com/<用户名>/<仓库>/main/amv.json`
   - 或走镜像：`https://gh-proxy.com/https://raw.githubusercontent.com/<用户名>/<仓库>/main/amv.json`

## amv.json 格式

```json
{
  "updated": "2026-12-15",
  "source": "self-computed by per-stock active chip pool",
  "unit_note": "v 为原始人民币数值；MA10 比较请用 v 本身，不要换算单位",
  "values": [
    {"date": "2026-11-01", "v": 1.234e13},
    {"date": "2026-12-15", "v": 1.456e13}
  ]
}
```

手机端：取最后一根的 `v` 作为 T-1 的 0AMV，与最近 10 根的均值（MA10）比较。

## 注意事项

- GitHub Actions 的 cron 用 UTC 时间，`30 8 * * 1-5` = 北京时间 16:30；
- 定时任务可能延迟几分钟；
- 如果新浪数据源在 GitHub 服务器上访问失败，工作流会失败，需要换数据源（欢迎反馈）；
- 中国节假日也会触发（数据不更新，`updated` 不变，脚本可据此判断）。
