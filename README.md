# 病历双签窗口期自动追踪器

## 项目简介

病历双签窗口期自动追踪器（EMR Signature Window Tracker）用于建模病历归档流程中「医生电子签名→质控师签章」的双签窗口期。

从 HIS/EMR 日志提取时间戳，自动识别「医生已签、质控未签」的高频时段，输出漏签风险清单与整改建议。

## 核心功能

- **日志解析**：支持 HIS/EMR 系统日志解析，提取签名事件
- **状态机追踪**：建模病历签名状态流转（待签→医生已签→质控已签→归档完成）
- **窗口期检测**：基于规则引擎检测超时未质控的病历
- **风险评估**：按科室/医生/病历类型计算漏签风险等级
- **HTML 报告**：生成可视化分析报告（漏签清单、科室分布图、时间分布图）
- **CLI 工具**：完整的命令行工具，支持 analyze/report/export/config 等命令

## 适用科室

- 病案室
- 质控科
- 信息科

## 技术栈

- Python 3.10+
- Rich CLI
- Jinja2 模板
- Pandas
- PyYAML

## 快速开始

### 安装依赖

```bash
pip install -r requirements.txt
```

### 分析日志

```bash
python main.py analyze --input data/sample_his_log.csv --input data/sample_emr_log.csv
```

### 生成报告

```bash
python main.py report --output output/report.html
```

### 导出数据

```bash
python main.py export --output output/export.csv
```

## 技术架构

```
┌─────────────────────────────────────────────────────────────────┐
│                         CLI 入口 (cli.py)                        │
│                   Rich UI / 命令解析 / 子命令                     │
└─────────────────────────────────────────────────────────────────┘
                                  │
        ┌─────────────────────────┼─────────────────────────┐
        ▼                         ▼                         ▼
┌───────────────┐        ┌───────────────┐        ┌───────────────┐
│  analyze 命令  │        │   report 命令  │        │   export 命令  │
│  日志分析引擎   │        │  HTML报告生成   │        │  数据导出模块   │
└───────────────┘        └───────────────┘        └───────────────┘
        │                         │                         │
        ▼                         ▼                         ▼
┌─────────────────────────────────────────────────────────────────┐
│                      核心模块层                                  │
│  ┌───────────┐  ┌───────────┐  ┌───────────┐  ┌───────────┐   │
│  │  解析器    │  │  提取器    │  │  状态机    │  │  规则引擎  │   │
│  │ parsers/  │  │ extractor │  │state_machine│  │rules_engine│   │
│  └───────────┘  └───────────┘  └───────────┘  └───────────┘   │
│  ┌───────────┐  ┌───────────┐  ┌───────────┐  ┌───────────┐   │
│  │  数据分析  │  │  配置管理  │  │  主数据    │  │  可视化   │   │
│  │ analytics │  │cfg_manager│  │master_data│  │visuals/  │   │
│  └───────────┘  └───────────┘  └───────────┘  └───────────┘   │
└─────────────────────────────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────────────────────────────┐
│                      数据适配器层                                │
│  ┌─────────────────────┐    ┌─────────────────────┐            │
│  │   HIS 日志适配器      │    │   EMR 日志适配器      │            │
│  │ adapters/his_adapter│    │ adapters/emr_adapter │            │
│  └─────────────────────┘    └─────────────────────┘            │
└─────────────────────────────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────────────────────────────┐
│                      数据源                                     │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐     │
│  │  HIS 日志     │    │  EMR 日志     │    │  配置/规则    │     │
│  │  (CSV)       │    │  (CSV)       │    │  (YAML)      │     │
│  └──────────────┘    └──────────────┘    └──────────────┘     │
└─────────────────────────────────────────────────────────────────┘
```

## 部署说明

### 环境要求

- Python 3.10+
- pip 包管理工具

### 安装步骤

1. **克隆项目**
```bash
git clone <项目地址>
cd emr-signature-window-tracker
```

2. **安装依赖**
```bash
pip install -r requirements.txt
```

3. **验证安装**
```bash
python main.py --version
```

### 配置文件

默认配置位于 `data/default_config.yaml`。可创建自定义配置：

```yaml
window_thresholds:
  default: 4h
  by_department:
    内科: 6h
    外科: 8h
  by_record_type:
    手术: 2h
    住院: 4h

risk_levels:
  high: 24h
  medium: 12h
  low: 4h
```

### 输出目录

- `output/` - 分析结果和报告输出目录
- `logs/` - 日志文件目录（自动创建）

## 使用案例

### 案例1：日常病历质控追踪

某三甲医院病案室每周一生成上周病历漏签报告：

```bash
# 每周一上午9点运行
python main.py analyze \
  --input data/his_log_weekly.csv \
  --input data/emr_log_weekly.csv \
  --output output/weekly_report.json

python main.py report \
  --input output/weekly_report.json \
  --output output/weekly_report.html
```

### 案例2：科室专项整治

针对内科漏签问题进行专项分析：

```bash
python main.py analyze \
  --input data/his_log.csv \
  --output output/internal_medicine.json

# 生成报告后，发给内科主任整改
python main.py export \
  --input output/internal_medicine.json \
  --output output/internal_medicine.csv
```

### 案例3：定时自动监控（Windows）

使用任务计划程序每天自动运行：

```batch
# 创建 run_daily.bat
@echo off
cd /d "%~dp0"
python main.py analyze --input data/daily_log.csv --output output/daily_result.json
python main.py report --input output/daily_result.json --output output/daily_report.html
```

### 案例4：定时自动监控（Linux）

使用 cron 定时任务：

```bash
# 每天上午9点运行
0 9 * * * cd /path/to/emr-signature-window-tracker && python main.py analyze --input data/daily_log.csv --output output/daily_result.json
```

## 项目结构

```
emr-signature-window-tracker/
├── data/               # 示例数据和配置
│   ├── sample_his_log.csv
│   ├── sample_emr_log.csv
│   ├── sample_config.yaml
│   └── README.md
├── templates/          # Jinja2 报告模板
│   └── report.html
├── docs/               # 文档
│   └── cli_guide.md
├── adapters/          # 数据适配器
│   ├── base_adapter.py
│   ├── standard_his_adapter.py
│   └── standard_emr_adapter.py
├── exporters/         # 数据导出
│   ├── csv_exporter.py
│   └── json_exporter.py
├── parsers/           # 日志解析器
│   ├── base_parser.py
│   ├── his_log_parser.py
│   └── emr_log_parser.py
├── visualizations/    # 可视化组件
│   ├── risk_heatmap.py
│   ├── doctor_ranking.py
│   └── time_distribution.py
├── tests/             # 测试
│   ├── test_*.py
│   └── conftest.py
├── output/            # 输出目录（自动创建）
├── logs/              # 日志目录（自动创建）
├── README.md
├── requirements.txt
├── INSTALL.md
└── .gitignore
```

## 配置说明

告警阈值可在 `data/default_config.yaml` 中配置：

```yaml
window_thresholds:
  default: 4h          # 默认窗口期（小时）
  by_department: {}    # 按科室配置
  by_record_type: {}   # 按病历类型配置

risk_levels:
  high: 24h            # 高风险阈值
  medium: 12h          # 中风险阈值
  low: 4h              # 低风险阈值
```

## 使用示例

### 1. 准备日志文件

确保日志文件为 CSV 格式，包含以下字段：
- `record_id`：病历号
- `patient_id`：患者ID
- `doctor_name`：医生姓名
- `doctor_sign_time`：医生签名时间
- `qc_sign_time`：质控师签名时间（可选）
- `record_status`：病历状态
- `department`：科室

### 2. 运行分析

```bash
python main.py analyze --input your_log.csv --config your_config.yaml
```

### 3. 查看报告

在浏览器中打开生成的 HTML 报告。

## License

MIT License

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAUqvbWW92zabJdCmN3CSwpsVM6sd` |
