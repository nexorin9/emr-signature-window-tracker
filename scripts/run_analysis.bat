@echo off
REM =============================================================================
REM 病历双签窗口期自动追踪器 - 定期分析脚本 (Windows)
REM =============================================================================
REM 用法:
REM   run_analysis.bat                    # 使用默认配置运行
REM   run_analysis.bat --config custom.yaml  # 使用自定义配置
REM
REM 定时任务设置 (Windows Task Scheduler):
REM   1. 打开"任务计划程序"
REM   2. 创建基本任务
REM   3. 设置触发器 (例如: 每天早上8点)
REM   4. 操作: 启动程序
REM   5. 程序/脚本: %PATH_TO_PROJECT%\scripts\run_analysis.bat
REM   6. 起始位置: %PATH_TO_PROJECT%\scripts
REM =============================================================================

setlocal enabledelayedexpansion

REM 获取脚本所在目录
set "SCRIPT_DIR=%~dp0"
set "PROJECT_DIR=%SCRIPT_DIR%.."

REM 清理路径末尾的反斜杠
set "PROJECT_DIR=%PROJECT_DIR:~0,-1%"
set "SCRIPT_DIR=%SCRIPT_DIR:~0,-1%"

REM 默认配置
set "DATA_DIR=%PROJECT_DIR%\data"
set "OUTPUT_DIR=%PROJECT_DIR%\output"
set "LOG_DIR=%PROJECT_DIR%\logs"
set "CONFIG_FILE=%DATA_DIR%\sample_config.yaml"

REM 生成时间戳
for /f "tokens=2 delims==" %%a in ('wmic OS Get localdatetime /value') do set "dt=%%a"
set "TIMESTAMP=%dt:~0,8%_%dt:~8,6%"
set "TIMESTAMP=%TIMESTAMP: =0%

REM 分析结果文件 (JSON)
set "ANALYSIS_FILE=%OUTPUT_DIR%\analysis_%TIMESTAMP%.json"

REM HTML报告文件
set "REPORT_FILE=%OUTPUT_DIR%\report_%TIMESTAMP%.html"

REM CSV导出文件
set "EXPORT_FILE=%OUTPUT_DIR%\export_%TIMESTAMP%.csv"

REM 日志文件
set "LOG_FILE=%LOG_DIR%\analysis_%TIMESTAMP%.log"

REM 创建必要的目录
if not exist "%OUTPUT_DIR%" mkdir "%OUTPUT_DIR%"
if not exist "%LOG_DIR%" mkdir "%LOG_DIR%"

REM 日志函数
set "LOG_ERROR=0"

goto :parse_args

:log
    echo [%TIMESTAMP%] %*
    echo [%TIMESTAMP%] %* >> "%LOG_FILE%"
    exit /b 0

:log_error
    set LOG_ERROR=1
    echo [%TIMESTAMP%] ERROR: %* 1>&2
    echo [%TIMESTAMP%] ERROR: %* >> "%LOG_FILE%"
    exit /b 0

:parse_args
REM 解析命令行参数
if "%~1"=="" goto :main
if "%~1"=="--config" (
    set "CONFIG_FILE=%~2"
    shift
    shift
    goto :parse_args
)
if "%~1"=="--input-dir" (
    set "INPUT_DIR=%~2"
    shift
    shift
    goto :parse_args
)
if "%~1"=="--output-dir" (
    set "OUTPUT_DIR=%~2"
    shift
    shift
    goto :parse_args
)
if "%~1"=="--help" goto :usage
if "%~1"=="-h" goto :usage
echo Unknown argument: %~1
goto :usage

:usage
    echo Usage: %~nx0 [options]
    echo Options:
    echo   --config ^<file^>    Specify config file path
    echo   --input-dir ^<dir^>  Specify input data directory
    echo   --output-dir ^<dir^> Specify output directory
    echo   --help, -h          Show this help message
    exit /b 1

:main
REM 确定输入文件目录
if defined INPUT_DIR (
    set "HIS_LOG=%INPUT_DIR%\sample_his_log.csv"
    set "EMR_LOG=%INPUT_DIR%\sample_emr_log.csv"
) else (
    set "HIS_LOG=%DATA_DIR%\sample_his_log.csv"
    set "EMR_LOG=%DATA_DIR%\sample_emr_log.csv"
)

REM 检查文件是否存在
if not exist "%HIS_LOG%" (
    call :log_error "HIS日志文件不存在: %HIS_LOG%"
    exit /b 1
)

if not exist "%EMR_LOG%" (
    call :log_error "EMR日志文件不存在: %EMR_LOG%"
    exit /b 1
)

if not exist "%CONFIG_FILE%" (
    call :log_error "配置文件不存在: %CONFIG_FILE%"
    exit /b 1
)

REM 更新日志文件路径中的时间戳
set "LOG_FILE=%LOG_DIR%\analysis_%TIMESTAMP%.log"

call :log "=========================================="
call :log "病历双签窗口期自动追踪器"
call :log "定期分析任务启动"
call :log "=========================================="
call :log "时间: %date% %time%"
call :log "输入目录: %INPUT_DIR%"
call :log "输出目录: %OUTPUT_DIR%"
call :log "配置文件: %CONFIG_FILE%"
call :log "日志文件: %LOG_FILE%"
call :log "=========================================="

REM 进入项目目录
cd /d "%PROJECT_DIR%"

REM 设置Python命令
set "PYTHON_CMD=python"

REM Step 1: 运行分析
set "ANALYSIS_OUTPUT=%OUTPUT_DIR%\analysis_latest.json"

call :log "[Step 1/3] 运行病历签名分析..."

%PYTHON_CMD% main.py analyze ^
    --input "%HIS_LOG%" ^
    --input "%EMR_LOG%" ^
    --config "%CONFIG_FILE%" ^
    --output "%ANALYSIS_OUTPUT%" 2>&1 | tee -a "%LOG_FILE%"

if errorlevel 1 (
    call :log_error "分析步骤失败"
    exit /b 1
)
call :log "分析完成: %ANALYSIS_OUTPUT%"

REM Step 2: 生成HTML报告
call :log "[Step 2/3] 生成HTML报告..."

%PYTHON_CMD% main.py report ^
    --input "%ANALYSIS_OUTPUT%" ^
    --output "%REPORT_FILE%" 2>&1 | tee -a "%LOG_FILE%"

if errorlevel 1 (
    call :log_error "报告生成步骤失败"
    exit /b 1
)
call :log "报告生成完成: %REPORT_FILE%"

REM Step 3: 导出CSV数据
call :log "[Step 3/3] 导出CSV数据..."

%PYTHON_CMD% main.py export ^
    --input "%ANALYSIS_OUTPUT%" ^
    --output "%EXPORT_FILE%" 2>&1 | tee -a "%LOG_FILE%"

if errorlevel 1 (
    call :log_error "导出步骤失败"
    exit /b 1
)
call :log "导出完成: %EXPORT_FILE%"

REM 清理旧文件 (Windows cmd版本 - 保留30天)
call :log "清理旧文件 (保留30天)..."
forfiles /P "%OUTPUT_DIR%" /S /M analysis_*.json /D -30 /C "cmd /c del @path" 2>nul || true
forfiles /P "%OUTPUT_DIR%" /S /M report_*.html /D -30 /C "cmd /c del @path" 2>nul || true
forfiles /P "%OUTPUT_DIR%" /S /M export_*.csv /D -30 /C "cmd /c del @path" 2>nul || true

REM 清理旧日志 (保留90天)
forfiles /P "%LOG_DIR%" /S /M *.log /D -90 /C "cmd /c del @path" 2>nul || true

call :log "=========================================="
call :log "分析任务完成"
call :log "时间: %date% %time%"
call :log "=========================================="
call :log "输出文件:"
call :log "  - 分析结果: %ANALYSIS_OUTPUT%"
call :log "  - HTML报告: %REPORT_FILE%"
call :log "  - CSV导出: %EXPORT_FILE%"
call :log "  - 日志文件: %LOG_FILE%"
call :log "=========================================="

if %LOG_ERROR%==1 (
    exit /b 1
)

exit /b 0