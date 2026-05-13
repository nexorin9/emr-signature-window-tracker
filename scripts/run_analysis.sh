#!/bin/bash
# =============================================================================
# 病历双签窗口期自动追踪器 - 定期分析脚本 (Linux/macOS)
# =============================================================================
# 用法:
#   ./run_analysis.sh                    # 使用默认配置运行
#   ./run_analysis.sh --config custom.yaml  # 使用自定义配置
#
# 定时任务示例 (crontab -e):
#   # 每天早上8点运行分析
#   0 8 * * * /path/to/emr-signature-window-tracker/scripts/run_analysis.sh
#
#   # 每小时运行一次
#   0 * * * * /path/to/emr-signature-window-tracker/scripts/run_analysis.sh
#
#   # 每周一早上7点运行
#   0 7 * * 1 /path/to/emr-signature-window-tracker/scripts/run_analysis.sh
# =============================================================================

set -e  # 遇到错误时退出

# 获取脚本所在目录 (无论从哪里调用)
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

# 默认配置
DATA_DIR="${PROJECT_DIR}/data"
OUTPUT_DIR="${PROJECT_DIR}/output"
LOG_DIR="${PROJECT_DIR}/logs"
CONFIG_FILE="${DATA_DIR}/sample_config.yaml"

# 分析结果文件 (JSON)
ANALYSIS_FILE="${OUTPUT_DIR}/analysis_$(date +%Y%m%d_%H%M%S).json"

# HTML报告文件
REPORT_FILE="${OUTPUT_DIR}/report_$(date +%Y%m%d_%H%M%S).html"

# CSV导出文件
EXPORT_FILE="${OUTPUT_DIR}/export_$(date +%Y%m%d_%H%M%S).csv"

# 日志文件
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
LOG_FILE="${LOG_DIR}/analysis_${TIMESTAMP}.log"

# 创建必要的目录
mkdir -p "${OUTPUT_DIR}"
mkdir -p "${LOG_DIR}"

# 日志函数
log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*" | tee -a "${LOG_FILE}"
}

log_error() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] ERROR: $*" | tee -a "${LOG_FILE}" >&2
}

# 解析命令行参数
while [[ $# -gt 0 ]]; do
    case $1 in
        --config)
            CONFIG_FILE="$2"
            shift 2
            ;;
        --input-dir)
            INPUT_DIR="$2"
            shift 2
            ;;
        --output-dir)
            OUTPUT_DIR="$2"
            shift 2
            ;;
        --help|-h)
            echo "用法: $0 [选项]"
            echo "选项:"
            echo "  --config <文件>    指定配置文件路径"
            echo "  --input-dir <目录> 指定输入数据目录"
            echo "  --output-dir <目录> 指定输出目录"
            echo "  --help, -h        显示此帮助信息"
            exit 0
            ;;
        *)
            log_error "未知参数: $1"
            exit 1
            ;;
    esac
done

# 确定输入文件目录
if [ -z "$INPUT_DIR" ]; then
    INPUT_DIR="${DATA_DIR}"
fi

# 查找日志文件
HIS_LOG="${INPUT_DIR}/sample_his_log.csv"
EMR_LOG="${INPUT_DIR}/sample_emr_log.csv"

if [ ! -f "$HIS_LOG" ]; then
    log_error "HIS日志文件不存在: $HIS_LOG"
    exit 1
fi

if [ ! -f "$EMR_LOG" ]; then
    log_error "EMR日志文件不存在: $EMR_LOG"
    exit 1
fi

if [ ! -f "$CONFIG_FILE" ]; then
    log_error "配置文件不存在: $CONFIG_FILE"
    exit 1
fi

log "=========================================="
log "病历双签窗口期自动追踪器"
log "定期分析任务启动"
log "=========================================="
log "时间: $(date)"
log "输入目录: ${INPUT_DIR}"
log "输出目录: ${OUTPUT_DIR}"
log "配置文件: ${CONFIG_FILE}"
log "日志文件: ${LOG_FILE}"
log "=========================================="

# 进入项目目录
cd "${PROJECT_DIR}"

# Step 1: 运行分析
log "[Step 1/3] 运行病历签名分析..."
ANALYSIS_OUTPUT="${OUTPUT_DIR}/analysis_latest.json"

python main.py analyze \
    --input "${HIS_LOG}" \
    --input "${EMR_LOG}" \
    --config "${CONFIG_FILE}" \
    --output "${ANALYSIS_OUTPUT}" \
    2>&1 | tee -a "${LOG_FILE}"

if [ $? -ne 0 ]; then
    log_error "分析步骤失败"
    exit 1
fi
log "分析完成: ${ANALYSIS_OUTPUT}"

# Step 2: 生成HTML报告
log "[Step 2/3] 生成HTML报告..."
python main.py report \
    --input "${ANALYSIS_OUTPUT}" \
    --output "${REPORT_FILE}" \
    2>&1 | tee -a "${LOG_FILE}"

if [ $? -ne 0 ]; then
    log_error "报告生成步骤失败"
    exit 1
fi
log "报告生成完成: ${REPORT_FILE}"

# Step 3: 导出CSV数据
log "[Step 3/3] 导出CSV数据..."
python main.py export \
    --input "${ANALYSIS_OUTPUT}" \
    --output "${EXPORT_FILE}" \
    2>&1 | tee -a "${LOG_FILE}"

if [ $? -ne 0 ]; then
    log_error "导出步骤失败"
    exit 1
fi
log "导出完成: ${EXPORT_FILE}"

# 清理旧文件 (保留最近30天的数据)
log "清理旧文件 (保留30天)..."
find "${OUTPUT_DIR}" -name "analysis_*.json" -mtime +30 -delete 2>/dev/null || true
find "${OUTPUT_DIR}" -name "report_*.html" -mtime +30 -delete 2>/dev/null || true
find "${OUTPUT_DIR}" -name "export_*.csv" -mtime +30 -delete 2>/dev/null || true

# 压缩旧日志
find "${LOG_DIR}" -name "analysis_*.log" -mtime +7 -exec gzip {} \; 2>/dev/null || true
find "${LOG_DIR}" -name "*.log.gz" -mtime +90 -delete 2>/dev/null || true

log "=========================================="
log "分析任务完成"
log "时间: $(date)"
log "=========================================="
log "输出文件:"
log "  - 分析结果: ${ANALYSIS_OUTPUT}"
log "  - HTML报告: ${REPORT_FILE}"
log "  - CSV导出: ${EXPORT_FILE}"
log "  - 日志文件: ${LOG_FILE}"
log "=========================================="

exit 0