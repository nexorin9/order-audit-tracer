# 医嘱闭环审计痕迹对比系统

将 HIS 医嘱、药房发药、护理执行记录时间线自动对齐，标出异常断点供人工复核。纯规则引擎，不依赖 LLM。

## 功能特性

- **多源数据适配**：支持 CSV 和 JSON 格式的 HIS 医嘱、药房发药、护理执行数据
- **时序对齐引擎**：按患者 ID + 医嘱 ID 分组，自动排序并对齐时间线
- **断点检测**：支持 5 种断点类型检测（时间矛盾、缺失环节、顺序异常、时间窗口超标、状态冲突）
- **多格式报告**：支持 JSON、CSV、HTML、Rich CLI 彩色输出
- **CLI 工具**：提供 analyze、view、stats、filter 等命令

## 安装

```bash
pip install -r requirements.txt
```

## 快速开始

### 1. 生成示例数据

```bash
python scripts/generate_sample_data.py
```

### 2. 分析数据

```bash
python -m src.cli analyze --data-dir data/sample --output output/report.json
```

### 3. 查看结果

```bash
python -m src.cli view --order-id ORD001
python -m src.cli stats --period 2024-01
```

## 命令参考

- `analyze` - 分析医嘱时间线，检测断点
- `view` - 查看单条医嘱时间线
- `stats` - 显示统计信息
- `filter` - 筛选分析结果
- `export` - 导出报告
- `generate-config` - 生成默认配置文件

## 配置

编辑 `config.yaml` 修改时间窗口阈值和检测规则开关。

## 项目结构

```
order-audit-tracer/
├── src/              # 源代码
│   ├── cli.py        # CLI 命令
│   ├── config.py     # 配置
│   ├── models.py     # 数据模型
│   ├── data_adapter.py  # 数据适配器
│   ├── timeline_aligner.py  # 时序对齐
│   ├── breakpoint_detector.py  # 断点检测
│   └── report_generator.py  # 报告生成
├── data/sample/      # 示例数据
├── tests/            # 测试
└── scripts/          # 工具脚本
```

## License

MIT

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |