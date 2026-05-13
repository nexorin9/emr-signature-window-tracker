# 定时任务配置指南

本文档说明如何为病历双签窗口期自动追踪器配置定时执行任务。

## 目录

- [Linux/macOS (cron)](#1-linuxmacOS-cron)
- [Windows (任务计划程序)](#2-windows-任务计划程序)

---

## 1. Linux/macOS (cron)

### 前置要求

1. 确保脚本有执行权限：
   ```bash
   chmod +x /path/to/emr-signature-window-tracker/scripts/run_analysis.sh
   ```

2. 确保 Python 环境可用（建议使用虚拟环境）

### 配置步骤

1. 编辑 crontab：
   ```bash
   crontab -e
   ```

2. 添加定时任务行

### 定时任务示例

```bash
# 每天早上8点运行
0 8 * * * /path/to/emr-signature-window-tracker/scripts/run_analysis.sh

# 每小时运行一次
0 * * * * /path/to/emr-signature-window-tracker/scripts/run_analysis.sh

# 每天运行三次 (8:00, 12:00, 18:00)
0 8,12,18 * * * /path/to/emr-signature-window-tracker/scripts/run_analysis.sh

# 每周一早上7点运行
0 7 * * 1 /path/to/emr-signature-window-tracker/scripts/run_analysis.sh

# 每月1号凌晨2点运行
0 2 1 * * /path/to/emr-signature-window-tracker/scripts/run_analysis.sh

# 工作日每天早上8点运行
0 8 * * 1-5 /path/to/emr-signature-window-tracker/scripts/run_analysis.sh
```

### crontab 时间格式说明

```
┌───────────── 分钟 (0-59)
│ ┌───────────── 小时 (0-23)
│ │ ┌───────────── 日期 (1-31)
│ │ │ ┌───────────── 月份 (1-12)
│ │ │ │ ┌───────────── 星期 (0-7, 0和7都是周日)
│ │ │ │ │
* * * * * command
```

### 使用自定义配置

```bash
# 使用自定义配置文件
0 8 * * * /path/to/emr-signature-window-tracker/scripts/run_analysis.sh --config /path/to/custom_config.yaml

# 使用自定义输入目录
0 8 * * * /path/to/emr-signature-window-tracker/scripts/run_analysis.sh --input-dir /path/to/custom_data

# 组合使用
0 8 * * * /path/to/emr-signature-window-tracker/scripts/run_analysis.sh --config /path/to/custom_config.yaml --output-dir /path/to/output
```

### 查看 cron 日志

```bash
# Debian/Ubuntu
grep CRON /var/log/syslog

# macOS
log show --predicate 'process == "cron"' --last 1d

# CentOS/RHEL
grep CRON /var/log/cron
```

### 常见问题

**Q: 脚本不执行怎么办？**
A: 检查以下几点：
1. 确认脚本有执行权限 (`chmod +x`)
2. 检查 cron 服务是否运行 (`service cron status`)
3. 确认路径使用绝对路径
4. 查看 cron 日志排查问题

**Q: Python 模块找不到？**
A: 在脚本开头添加 Python 路径：
```bash
export PATH="/usr/bin:/usr/local/bin:$PATH"
export PYTHONPATH="/path/to/emr-signature-window-tracker:$PYTHONPATH"
```

---

## 2. Windows (任务计划程序)

### 前置要求

1. 确保 Python 已安装并添加到 PATH
2. 建议使用完整路径或虚拟环境

### 配置步骤

#### 方法一：使用脚本创建任务 (PowerShell)

```powershell
# 创建每天早上8点执行的任务
$action = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c C:\path\to\emr-signature-window-tracker\scripts\run_analysis.bat"
$trigger = New-ScheduledTaskTrigger -Daily -At "8:00AM"
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -Action $action -Trigger $trigger -TaskName "EMR签名追踪分析" -Description "病历双签窗口期自动追踪" -Settings $settings
```

#### 方法二：图形界面操作

1. 打开「任务计划程序」(Task Scheduler)
   - Win + R → 输入 `taskschd.msc` → 回车

2. 创建基本任务
   - 点击右侧「创建基本任务」
   - 输入任务名称：`EMR签名追踪分析`

3. 设置触发器
   - 选择触发频率（每天、每周等）
   - 设置具体时间（例：08:00）

4. 设置操作
   - 选择「启动程序」
   - 程序：`cmd.exe`
   - 参数：`/c C:\path\to\emr-signature-window-tracker\scripts\run_analysis.bat`
   - 起始位置：`C:\path\to\emr-signature-window-tracker\scripts`

5. 完成创建

### 定时任务示例

```powershell
# 每天早上8点
$trigger = New-ScheduledTaskTrigger -Daily -At "8:00AM"

# 每周一早上7点
$trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday -At "7:00AM"

# 每月1号凌晨2点
$trigger = New-ScheduledTaskTrigger -Daily -At "2:00AM"
# 然后修改任务，将「起始于」设为每月1号

# 工作日每天早上8点
$trigger = New-ScheduledTaskTrigger -Daily -At "8:00AM"
# 在任务属性中设置「周」并选择「星期一」到「星期五」
```

### 高级配置

#### 使用自定义配置

创建批处理文件 `run_custom.bat`：
```batch
@echo off
cd /d C:\path\to\emr-signature-window-tracker
call C:\path\to\emr-signature-window-tracker\scripts\run_analysis.bat --config C:\path\to\custom_config.yaml
```

#### 发送邮件通知 (需要配置 SMTP)

在脚本末尾添加错误检查逻辑：
```batch
if %ERRORLEVEL% NEQ 0 (
    echo Analysis failed at %date% %time% | mail -s "EMR Tracker Failed" admin@hospital.com
)
```

### 查看任务历史

1. 打开「任务计划程序」
2. 在左侧树形菜单中找到你的任务
3. 点击「历史」选项卡

或者使用 PowerShell：
```powershell
Get-ScheduledTask -TaskName "EMR签名追踪分析" | Get-ScheduledTaskInfo
```

### 常见问题

**Q: 任务不执行怎么办？**
A: 检查以下几点：
1. 确认任务状态为「就绪」
2. 检查「条件」选项卡中的电源设置
3. 确认账户有执行权限
4. 查看任务历史记录中的错误信息

**Q: Python 命令找不到？**
A: 在批处理文件中指定完整 Python 路径：
```batch
set "PYTHON_CMD=C:\Python310\python.exe"
```

**Q: 中文输出乱码？**
A: 在脚本开头添加：
```batch
chcp 65001 >nul
```

---

## 3. 监控与告警

### 日志监控

分析日志文件位置：
- Linux/macOS: `emr-signature-window-tracker/logs/`
- Windows: `emr-signature-window-tracker\logs\`

查看最近的分析结果：
```bash
# Linux/macOS
tail -n 50 emr-signature-window-tracker/logs/analysis_*.log | sort

# Windows PowerShell
Get-Content emr-signature-window-tracker\logs\*.log | Select-Object -Last 50
```

### 磁盘空间管理

定时清理旧文件（已内置于脚本）：
- 分析结果保留30天
- 日志文件保留90天（压缩后）

如需手动清理：
```bash
# Linux/macOS
find emr-signature-window-tracker/output -name "*.json" -mtime +30 -delete
find emr-signature-window-tracker/output -name "*.html" -mtime +30 -delete
find emr-signature-window-tracker/logs -name "*.log.gz" -mtime +90 -delete

# Windows (PowerShell)
Get-ChildItem -Path emr-signature-window-tracker\output -Recurse -File | Where-Object {$_.LastWriteTime -lt (Get-Date).AddDays(-30)} | Remove-Item
```

### 性能调优

对于数据量大的医院：
1. 考虑使用数据库替代 CSV 文件
2. 优化日志轮转策略
3. 使用后台任务避免阻塞

---

## 4. 最佳实践

1. **始终使用绝对路径** - 避免 cron/scheduler 环境下路径问题

2. **日志管理** - 定期检查日志文件，确保磁盘空间充足

3. **错误处理** - 配置邮件或短信通知，及时发现任务失败

4. **测试环境验证** - 首次配置前先手动执行脚本验证

5. **版本更新** - 更新脚本后重新测试定时任务

6. **备份配置** - 定期备份配置文件和分析结果

---

## 5. 相关文件

| 文件 | 说明 |
|------|------|
| `scripts/run_analysis.sh` | Linux/macOS 执行脚本 |
| `scripts/run_analysis.bat` | Windows 执行脚本 |
| `data/sample_config.yaml` | 示例配置文件 |
| `output/` | 分析结果输出目录 |
| `logs/` | 日志文件目录 |
