# 病历双签窗口期自动追踪器 - CLI 使用指南

## 目录

- [概述](#概述)
- [全局选项](#全局选项)
- [命令详解](#命令详解)
  - [analyze - 分析日志](#analyze---分析日志)
  - [report - 生成HTML报告](#report---生成html报告)
  - [export - 导出数据](#export---导出数据)
  - [config - 配置管理](#config---配置管理)
  - [confirm - 整改确认管理](#confirm---整改确认管理)
- [使用示例](#使用示例)
- [常见问题](#常见问题)

---

## 概述

`emr-tracker` 是病历双签窗口期自动追踪器的命令行工具，用于分析HIS/EMR日志，自动识别「医生已签、质控未签」的高风险时段，帮助病案室和质控科追踪漏签风险。

### 快速开始

```bash
# 安装依赖
pip install -r requirements.txt

# 分析日志
python main.py analyze --input data/sample_his_log.csv --input data/sample_emr_log.csv

# 生成报告
python main.py report --output output/report.html

# 导出数据
python main.py export --output output/export.csv
```

---

## 全局选项

| 选项 | 说明 |
|------|------|
| `--version`, `-v` | 显示版本信息 |
| `--verbose` | 输出详细调试信息 |
| `--log FILE` | 指定日志文件路径 |

---

## 命令详解

### analyze - 分析日志

分析HIS/EMR日志文件，提取签名事件并识别双签窗口期风险。

#### 命令格式

```bash
python main.py analyze --input <文件路径> [--input <文件路径>] [选项]
```

#### 参数说明

| 参数 | 必填 | 说明 |
|------|------|------|
| `--input`, `-i` | 是 | 输入日志文件路径，支持CSV格式，可多次指定多个文件 |

| 选项 | 说明 |
|------|------|
| `--output`, `-o` | 输出结果文件路径（JSON格式） |
| `--config`, `-c` | 配置文件路径（YAML格式） |

#### 输出内容

- **分析结果摘要**：总病历数、各状态数量、高风险病历数、平均窗口时长
- **科室分布表**：各科室的签名状态统计
- **漏签风险清单**：医生已签但质控未签的病历列表（含风险等级）

#### 示例

**示例1：分析单个日志文件**

```bash
python main.py analyze --input data/sample_his_log.csv
```

**示例2：分析多个日志文件**

```bash
python main.py analyze \
  --input data/sample_his_log.csv \
  --input data/sample_emr_log.csv
```

**示例3：使用自定义配置并保存结果**

```bash
python main.py analyze \
  --input data/sample_his_log.csv \
  --input data/sample_emr_log.csv \
  --config data/sample_config.yaml \
  --output output/analysis_result.json
```

---

### report - 生成HTML报告

基于分析结果生成HTML格式的可视化报告。

#### 命令格式

```bash
python main.py report [--input <文件路径>] [--output <输出路径>]
```

#### 参数说明

| 参数 | 必填 | 说明 |
|------|------|------|
| `--input`, `-i` | 否 | 分析结果输入文件（JSON格式），不指定则使用示例数据 |
| `--output`, `-o` | 否 | HTML报告输出路径，默认 `output/report.html` |

#### 报告内容

- **摘要卡片**：总病历数、漏签风险数、高风险数、平均窗口时长
- **漏签风险清单表**：病历号、科室、医生、签名时间、窗口时长、风险等级
- **科室分布图**：ECharts饼图
- **时间分布图**：ECharts折线图
- **医生排名表**：按漏签次数排名

#### 示例

**示例1：使用分析结果生成报告**

```bash
python main.py report \
  --input output/analysis_result.json \
  --output output/report.html
```

**示例2：生成默认报告**

```bash
python main.py report
```

---

### export - 导出数据

将分析结果导出为CSV或JSON格式，方便进一步分析或导入其他系统。

#### 命令格式

```bash
python main.py export [--input <文件路径>] [--output <输出路径>]
```

#### 参数说明

| 参数 | 必填 | 说明 |
|------|------|------|
| `--input`, `-i` | 否 | 分析结果输入文件（JSON格式） |
| `--output`, `-o` | 否 | CSV输出路径，默认 `output/export.csv` |

#### 导出内容

- **漏签清单**：病历号、科室、医生、状态、医生签名时间、质控签名时间、窗口时长
- **统计数据**：按科室/医生/病历类型的统计汇总
- **完整分析结果**：包含所有明细数据

#### 示例

**示例1：导出为CSV**

```bash
python main.py export --output output/export.csv
```

**示例2：指定输入文件导出**

```bash
python main.py export \
  --input output/analysis_result.json \
  --output output/export.csv
```

---

### config - 配置管理

查看或保存告警规则配置。

#### 命令格式

```bash
python main.py config [--config <文件路径>] [--action <操作>]
```

#### 参数说明

| 参数 | 必填 | 说明 |
|------|------|------|
| `--config`, `-c` | 否 | 配置文件路径（YAML格式） |
| `--action`, `-a` | 否 | 操作类型：`show`（查看，默认）或 `save`（保存） |

#### 规则配置说明

支持按以下维度配置不同的告警阈值：

- **科室维度**：不同科室可设置不同的窗口期阈值
- **医生维度**：可针对特定医生设置阈值
- **病历类型维度**：不同病历类型（如住院/门诊/手术）可设置不同阈值

**默认阈值规则**：

| 风险等级 | 阈值（小时） | 说明 |
|----------|-------------|------|
| 低风险 | > 24 | 窗口期超过24小时 |
| 中风险 | > 8 | 窗口期超过8小时 |
| 高风险 | > 4 | 窗口期超过4小时 |
| 危急 | > 2 | 窗口期超过2小时 |

#### 示例

**示例1：查看当前配置**

```bash
python main.py config
```

**示例2：查看当前配置（显式指定）**

```bash
python main.py config --action show
```

**示例3：加载并查看配置**

```bash
python main.py config --config data/sample_config.yaml
```

**示例4：保存当前配置到文件**

```bash
python main.py config --config output/my_config.yaml --action save
```

---

### confirm - 整改确认管理

记录病历漏签整改确认信息，当用户完成整改后可调用确认，系统更新整改状态。

#### 命令格式

```bash
python main.py confirm [--record-id <病历号>] [--confirmed-by <确认人>] [--notes <备注>] [--action <操作>]
```

#### 参数说明

| 参数 | 必填 | 说明 |
|------|------|------|
| `--record-id`, `-r` | 是（add/delete） | 病历记录ID |
| `--confirmed-by`, `-b` | 否 | 确认人姓名，默认「系统用户」 |
| `--notes`, `-n` | 否 | 备注说明 |
| `--action`, `-a` | 否 | 操作类型：`add`（添加确认）、`list`（列出确认）、`stat`（查看统计）、`delete`（删除确认），默认 `add` |

#### 操作类型

| 操作 | 说明 |
|------|------|
| `add` | 添加整改确认记录（默认） |
| `list` | 列出所有确认记录 |
| `stat` | 查看确认统计信息 |
| `delete` | 删除指定记录的确认 |

#### 示例

**示例1：添加整改确认**

```bash
python main.py confirm --record-id MR001 --confirmed-by "张三" --notes "医生已补签质控"
```

**示例2：查看所有确认记录**

```bash
python main.py confirm --action list
```

**示例3：查看确认统计**

```bash
python main.py confirm --action stat
```

**示例4：删除确认记录**

```bash
python main.py confirm --record-id MR001 --action delete
```

---

## 使用示例

### 完整工作流程

**Step 1：准备日志文件**

将HIS系统和EMR系统的日志文件准备好，保存为CSV格式。

日志文件格式要求：
- 必须包含列：`record_id`（病历号）、`patient_id`（患者ID）
- 医生签名时间列：`doctor_sign_time`（格式：YYYY-MM-DD HH:MM:SS）
- 质控签名时间列：`qc_sign_time`（格式：YYYY-MM-DD HH:MM:SS）
- 其他可选列：`department`（科室）、`doctor`（医生）、`record_type`（病历类型）

**Step 2：运行分析**

```bash
python main.py analyze \
  --input data/his_log_20250508.csv \
  --input data/emr_log_20250508.csv \
  --output output/analysis_20250508.json \
  --verbose
```

**Step 3：查看分析结果**

控制台会输出：
- 分析结果摘要（总病历数、各状态数量、高风险数）
- 科室分布表
- 漏签风险清单（最多显示20条）

**Step 4：生成可视化报告**

```bash
python main.py report \
  --input output/analysis_20250508.json \
  --output output/report_20250508.html
```

**Step 5：导出数据**

```bash
python main.py export \
  --input output/analysis_20250508.json \
  --output output/export_20250508.csv
```

**Step 6：整改确认**

```bash
python main.py confirm --record-id MR001 --confirmed-by "张三" --notes "医生已补签质控"
```

---

### 批量处理示例

**按日期批量分析：**

```bash
# 分析最近7天的日志
for date in {01..07}; do
  python main.py analyze \
    --input "data/his_log_202505${date}.csv" \
    --output "output/analysis_202505${date}.json"
done
```

**合并多日报告：**

```bash
# 使用Python脚本合并分析结果
python -c "
import json
import glob

results = []
for f in sorted(glob.glob('output/analysis_202505*.json')):
    with open(f) as fp:
        results.append(json.load(fp))

# 合并统计
total = sum(r['total_records'] for r in results)
high_risk = sum(r['high_risk_count'] for r in results)

print(f'汇总：总病历 {total}，高风险 {high_risk}')
"
```

---

## 常见问题

### Q1：日志文件格式不对怎么办？

**A**：系统支持通过适配器层适配不同格式的日志。默认情况下：
- 文件名包含 `his` 的文件使用 `HisLogParser` 解析
- 文件名包含 `emr` 的文件使用 `EmrLogParser` 解析

如果格式不符，可以：
1. 重命名文件使其包含 `his` 或 `emr` 关键词
2. 或者创建自定义适配器（参考 `adapters/` 目录）

### Q2：分析结果显示"未解析到任何日志条目"？

**A**：请检查：
1. CSV文件是否存在且路径正确
2. CSV文件是否有表头
3. 是否指定了正确的 `--input` 参数
4. 使用 `--verbose` 查看详细日志

### Q3：如何自定义告警阈值？

**A**：创建YAML配置文件，例如：

```yaml
rules:
  - rule_id: "dept_internal_medicine"
    department: "内科"
    threshold_hours: 6  # 内科设置6小时阈值
    risk_level: "HIGH"
    enabled: true

  - rule_id: "doctor_zhang"
    doctor: "张医生"
    threshold_hours: 4  # 张医生设置4小时阈值
    risk_level: "HIGH"
    enabled: true
```

然后运行：
```bash
python main.py analyze --input data/log.csv --config my_config.yaml
```

### Q4：报告中的图表无法显示？

**A**：HTML报告使用ECharts库。请确保：
1. 浏览器网络连接正常（ECharts从CDN加载）
2. 或者将ECharts下载到本地并修改模板

### Q5：如何查看更详细的调试信息？

**A**：使用 `--verbose` 选项：

```bash
python main.py analyze --input data/log.csv --verbose --log debug.log
```

这会输出详细的调试日志到控制台和 `debug.log` 文件。

### Q6：导出的CSV文件编码乱码？

**A**：系统默认使用 `utf-8-sig` 编码（带BOM的UTF-8），适合Excel打开。如果仍有乱码，可以：
1. 使用Excel打开时选择「从文本文件导入」
2. 或者手动指定编码打开CSV文件

### Q7：支持哪些操作系统？

**A**：支持 Windows、Linux、macOS。只要安装了 Python 3.8+ 即可运行。

### Q8：如何设置定时自动分析？

**A**：

**Windows - 使用任务计划程序：**

```batch
# 创建批处理文件 run_analysis.bat
@echo off
cd /d "%~dp0"
python main.py analyze --input data/daily_log.csv --output output/daily_result.json
```

然后在「任务计划程序」中添加每日定时任务。

**Linux - 使用 cron：**

```bash
# 编辑 crontab
crontab -e

# 添加定时任务（每天上午9点运行）
0 9 * * * cd /path/to/emr-signature-window-tracker && python main.py analyze --input data/daily_log.csv --output output/daily_result.json
```

---

## 技术支持

- 项目地址：[GitHub仓库]
- 问题反馈：[Issues页面]

---

## 附录：退出码

| 退出码 | 说明 |
|--------|------|
| 0 | 执行成功 |
| 1 | 执行失败（参数错误、文件不存在等） |
| 130 | 操作被用户取消（Ctrl+C） |
