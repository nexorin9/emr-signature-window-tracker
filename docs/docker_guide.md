# Docker 部署指南
# EMR Signature Window Tracker - Docker Deployment Guide

## 快速开始

### 构建 Docker 镜像

```bash
# 进入项目目录
cd emr-signature-window-tracker

# 构建镜像
docker build -t emr-tracker:latest .

# 查看镜像
docker images emr-tracker
```

### 使用 Docker Compose 运行

```bash
# 启动所有服务
docker-compose up

# 后台运行
docker-compose up -d

# 查看服务日志
docker-compose logs -f emr-tracker

# 停止服务
docker-compose down
```

## 目录结构

Docker 部署时会挂载以下目录：

| 宿主机路径 | 容器内路径 | 说明 |
|-----------|-----------|------|
| ./data | /app/data:ro | 日志数据文件（只读） |
| ./output | /app/output | 分析结果和报告输出 |
| ./logs | /app/logs | 日志文件 |
| ./config | /app/config:ro | 自定义配置文件（可选） |

## 使用示例

### 分析日志

```bash
# 使用 Docker 运行分析
docker run --rm \
  -v $(pwd)/data:/app/data:ro \
  -v $(pwd)/output:/app/output \
  emr-tracker:latest \
  analyze --input data/sample_his_log.csv --input data/sample_emr_log.csv --output output/analysis.json
```

### 生成报告

```bash
# 使用 Docker 生成报告
docker run --rm \
  -v $(pwd)/output:/app/output \
  emr-tracker:latest \
  report --input output/analysis.json --output output/report.html
```

### 查看配置

```bash
# 使用 Docker 查看配置
docker run --rm \
  -v $(pwd)/data:/app/data:ro \
  emr-tracker:latest \
  config --action show
```

## 定时任务配置

### Linux (cron)

```bash
# 编辑 crontab
crontab -e

# 每天早上8点运行分析
0 8 * * * cd /path/to/emr-signature-window-tracker && docker-compose up -d --build emr-tracker
```

### Windows (Task Scheduler)

```batch
# 创建定时任务脚本 run_analysis.bat
@echo off
cd /d D:\path\to\emr-signature-window-tracker
docker-compose up --build emr-tracker
```

## 环境变量

| 变量名 | 默认值 | 说明 |
|-------|-------|------|
| PYTHONUNBUFFERED | 1 | 实时输出日志 |
| TZ | Asia/Shanghai | 时区设置 |

## 故障排查

### 查看容器日志

```bash
# 查看所有服务日志
docker-compose logs

# 查看特定服务日志
docker-compose logs emr-tracker
```

### 进入容器调试

```bash
# 进入容器
docker-compose run --rm emr-tracker /bin/bash

# 在容器内运行命令
docker-compose exec emr-tracker python main.py --help
```

### 常见问题

#### 权限问题

如果遇到文件权限问题：

```bash
# 设置目录权限
chmod -R 777 data output logs
```

#### 网络问题

如果需要配置代理：

```bash
# 构建时配置代理
docker build --build-arg HTTP_PROXY=http://proxy:8080 .
```
