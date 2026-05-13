# 安装指南

## 环境要求

- Python 3.10 或更高版本
- pip（Python 包管理器）

## 安装步骤

### 1. 克隆或下载项目

```bash
git clone <repository-url>
cd emr-signature-window-tracker
```

### 2. 创建虚拟环境（推荐）

**Linux/macOS:**
```bash
python3 -m venv venv
source venv/bin/activate
```

**Windows:**
```bash
python -m venv venv
venv\Scripts\activate
```

### 3. 安装依赖

```bash
pip install -r requirements.txt
```

### 4. 验证安装

```bash
python main.py --version
```

## 依赖说明

| 依赖包 | 版本 | 用途 |
|--------|------|------|
| rich | >=13.0.0 | CLI 界面美化 |
| jinja2 | >=3.0.0 | HTML 报告模板引擎 |
| pyyaml | >=6.0 | 配置文件解析 |
| pytest | >=7.0.0 | 单元测试框架 |
| pytest-cov | >=4.0.0 | 测试覆盖率报告 |

## 快速开始

### 分析日志文件

```bash
python main.py analyze --input data/sample_his_log.csv --input data/sample_emr_log.csv
```

### 生成 HTML 报告

```bash
python main.py report --output output/report.html
```

### 导出分析结果

```bash
python main.py export --output output/export.csv
```

### 查看帮助

```bash
python main.py --help
```

## 卸载

```bash
pip uninstall -r requirements.txt
```
