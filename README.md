# auto-paint

画板，使用 AutoLang / AutoUI 开发的独立应用。

更新：2026-11-02。002 work段完成（待复审）：独立运行门VM50/50×2、Vue45/45×2、desktop_mcp31/31连续绿（坏tool负控非零）；修复vue后端断开导出假成功。001的VM27/27、Vue22/22为001冻结记录。

## 运行

安装对应版本的 `auto` CLI 后，从本仓根执行：

```sh
auto run -r vm              # 桌面（iced/VM）档
auto run -r vue --server vm # 浏览器（vue）档：front 17834 + 后端 17835
```

前端端口：`17834`；导出后端端口：`17835`（`pac.at` `back_port`）。

**vue 档必须带 `--server vm`**：本 app 无 rust 后端，默认 `auto run`
（rust 后端生成）不可用；导出（SVG）依赖 17835 的 VM HTTP 服务，后端断开
时导出显式失败（无假成功）、画布与已保存工程不变，恢复后下一次导出成功。

共享 StyleKit 已固定在 `vendor/stylekit`，无需相邻 auto-lang 示例目录。

## 验收

```sh
python tests/basic/verify_basic.py --profile vm    # 50 项（001 V组 + 002 P组）
python tests/basic/verify_basic.py --profile vue   # 45 项（17834/17835 需空闲；运行自有持久浏览器 profile）
AUTO_BIN=<auto CLI> python tests/desktop_mcp.py    # VM 轨回归 31 项（必须显式指定 AUTO_BIN）
AUTO_UI_TOOL_BIN=<auto-ui-tool.exe> python -m unittest discover -s tests -p ace_acceptance.py -v  # ACE 验收
```

能力范围与合同见 [docs/specs/paint/basic-capabilities.md](docs/specs/paint/basic-capabilities.md)；独立运行边界（两 profile、存储身份、冷准备、后端生命周期）见 [docs/specs/paint/standalone-runtime.md](docs/specs/paint/standalone-runtime.md)。

## 来源与组合

来源提交、路径与文件 hash 见 `SOURCE-IMPORT.json`。首次导入提交保留在 `source-sync` 分支；完整 v0.5 恢复后从该基线导入差异，再与产品开发线合并。

AutoOS 通过 [`apps/auto-paint`](https://github.com/auto-stack/auto-os/tree/main/apps/auto-paint) submodule 固定本仓版本；教学 Demo 保留在来源仓。

已有测试随源导入；端口与平台相关测试需要按本仓配置准备运行环境。安装/启动与双端完整功能验收是不同检查项。

## 基本能力补齐计划（2026-10-29）

[PAINT-001：可靠像素画板、保存恢复与作品导出](docs/plans/archived/001-reliable-pixel-paint.md) 为本app的基础能力执行合同（已交付归档），实施与双端验收见计划 §8/§9 与 [T-01 能力决策](docs/plans/evidence/001/capability-decision.md)。
总状态与前置见 [AutoOS B类总跟踪表](https://github.com/auto-stack/auto-os/blob/main/docs/plans/b-apps-basic-capabilities.md)。基础能力通过后再考虑Linux；A类统一等待 auto-os-distro 完成 Nix＋COSMIC 基础，后续增强另会话。

开发使用独立 clone `D:/autostack/auto-paint` 的 main；AutoOS 内对应子模块仅固定已交付提交，流程见 [App开发与子模块](https://github.com/auto-stack/auto-os/blob/main/docs/design/strategy/app-submodule-workflow.md)。


## 当前后续计划（2026-11-02）

[PAINT-002：独立运行、跨重启工程与SVG验收](docs/plans/archived/002-standalone-project-and-svg.md) **已交付归档/r1、7/7**（2026-11-02）：两profile真实编辑/跨进程强杀重开/下一次编辑/SVG逐格oracle全绿（vm 50/0×5连续绿跨独立上下文、vue 45/45、desktop_mcp31/31、坏tool负控非零）；修复vue后端断开导出假成功（app.at Export try/catch，PAINT-002唯一实证业务缺口）；独立复审3轮（2轮needs_fix修复后pass，红跑全披露）。

T-00决策稿见 [docs/plans/evidence/002/standalone-decision.md](docs/plans/evidence/002/standalone-decision.md)；探针与负控原始证据在 `D:/autostack/plan-artifacts/paint-002/`（本地，不入库）。复审通过后由merge归档/push。

[路线图](docs/roadmap-v0.6.md) · [现实现规范](docs/specs/paint/basic-capabilities.md) · [独立运行规范](docs/specs/paint/standalone-runtime.md)。开发与顺序复审在D:/autostack/auto-paint独立clone main，一app一写入者（复审期间暂停实现写入）；不在OS组合子模块开发，不建junction/symlink。归档/merge只完成本app的Spec/计划/提交push与自有临时产物收尾，不更新AutoOS gitlink、manifest或.gitmodules。

保留16×16与SVG范围。VM文件KV、Vue同源localStorage不自动共享（两个已声明profile，不互享不是数据丢失）。PNG、图层/大画布和跨端同步另排。

## 主题（auto-os/PLAN-056 接入）

本产品已接入 AutoUI **官方主题包**正式消费面（2026-11-03，PLAN-056 T-03）：

- `vendor/themes` 为 UI 管理渠道发布的固定版本快照（`themes` 0.2.0，内容
  digest `9fa07742dc68aa5377ae06cb2d966386002063f184c515b6c5dddf8a6bef838e`），
  经 `pac.at` `dep themes` 消费；快照不可二次编辑、非第二权威源。
- 主合同在 **auto-os/PLAN-056**：pac `theme` 显式键移除（原 `dark`）=
  **follow 宿主**；`src/front/app.at` `design { theme: "Auto", mode: "dark" }`
  为独立默认腿（本产品无 dark_mode 位，静态 dark 承接原默认 chrome 语义）；
  `use themes.themes: Auto` 注册收集链（C-11 合同）。
- **内容域豁免**：画布 256 像素为受验证 hex 真值（PAINT-001 词汇表），SVG
  导出与工程格式身份不随主题映射染色；16×16/SVG/两 profile 各自 storage
  原样。
