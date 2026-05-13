"""
日志和错误处理模块
提供统一的日志管理和错误处理功能，支持DEBUG/INFO/WARNING/ERROR级别，输出到文件和控制台
"""

import logging
import traceback
from pathlib import Path
from datetime import datetime
from functools import wraps
from typing import Optional, Callable, Any
from logging.handlers import RotatingFileHandler, TimedRotatingFileHandler


class EMRTrackerError(Exception):
    """病历追踪器基础异常类"""

    def __init__(self, message: str = "病历追踪器发生错误", code: Optional[str] = None):
        self.message = message
        self.code = code
        super().__init__(self.message)

    def __str__(self):
        if self.code:
            return f"[{self.code}] {self.message}"
        return self.message


class ParserError(EMRTrackerError):
    """日志解析错误"""

    def __init__(
        self,
        message: str = "日志解析失败",
        file_path: Optional[str] = None,
        line: Optional[int] = None,
    ):
        super().__init__(message, code="PARSER_ERROR")
        self.file_path = file_path
        self.line = line

    def __str__(self):
        if self.file_path and self.line:
            return f"[{self.code}] {self.message} - 文件: {self.file_path}, 行号: {self.line}"
        elif self.file_path:
            return f"[{self.code}] {self.message} - 文件: {self.file_path}"
        return f"[{self.code}] {self.message}"


class DataValidationError(EMRTrackerError):
    """数据验证错误"""

    def __init__(
        self,
        message: str = "数据验证失败",
        field: Optional[str] = None,
        value: Any = None,
    ):
        super().__init__(message, code="VALIDATION_ERROR")
        self.field = field
        self.value = value

    def __str__(self):
        if self.field:
            return (
                f"[{self.code}] {self.message} - 字段: {self.field}, 值: {self.value}"
            )
        return f"[{self.code}] {self.message}"


class ConfigurationError(EMRTrackerError):
    """配置错误"""

    def __init__(self, message: str = "配置错误", config_key: Optional[str] = None):
        super().__init__(message, code="CONFIG_ERROR")
        self.config_key = config_key

    def __str__(self):
        if self.config_key:
            return f"[{self.code}] {self.message} - 配置项: {self.config_key}"
        return f"[{self.code}] {self.message}"


class StateMachineError(EMRTrackerError):
    """状态机错误"""

    def __init__(
        self,
        message: str = "状态机错误",
        current_state: Optional[str] = None,
        event: Optional[str] = None,
    ):
        super().__init__(message, code="STATE_MACHINE_ERROR")
        self.current_state = current_state
        self.event = event

    def __str__(self):
        parts = [f"[{self.code}] {self.message}"]
        if self.current_state:
            parts.append(f"当前状态: {self.current_state}")
        if self.event:
            parts.append(f"事件: {self.event}")
        return " - ".join(parts)


class ExportError(EMRTrackerError):
    """导出错误"""

    def __init__(self, message: str = "导出失败", file_path: Optional[str] = None):
        super().__init__(message, code="EXPORT_ERROR")
        self.file_path = file_path

    def __str__(self):
        if self.file_path:
            return f"[{self.code}] {self.message} - 文件: {self.file_path}"
        return f"[{self.code}] {self.message}"


class WindowAnalysisError(EMRTrackerError):
    """窗口分析错误"""

    def __init__(self, message: str = "窗口分析失败", record_id: Optional[str] = None):
        super().__init__(message, code="ANALYSIS_ERROR")
        self.record_id = record_id

    def __str__(self):
        if self.record_id:
            return f"[{self.code}] {self.message} - 病历号: {self.record_id}"
        return f"[{self.code}] {self.message}"


class LoggerManager:
    """日志管理器"""

    _instance: Optional["LoggerManager"] = None
    _logger: Optional[logging.Logger] = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if self._logger is None:
            self._logger = self._create_logger()

    @staticmethod
    def _create_logger() -> logging.Logger:
        """创建日志记录器"""
        logger = logging.getLogger("emr_tracker")
        logger.setLevel(logging.DEBUG)
        logger.handlers.clear()
        return logger

    def setup(
        self,
        level: str = "INFO",
        log_file: Optional[str] = None,
        log_dir: Optional[str] = None,
        rotation: str = "size",
        max_bytes: int = 10 * 1024 * 1024,
        backup_count: int = 5,
        when: str = "midnight",
        interval: int = 1,
        console: bool = True,
    ) -> None:
        """
        配置日志

        Args:
            level: 日志级别 (DEBUG/INFO/WARNING/ERROR)
            log_file: 日志文件名（单独指定，不使用log_dir时）
            log_dir: 日志目录（会自动拼接日志文件名）
            rotation: 轮转方式 "size" 或 "time"
            max_bytes: 按大小轮转时单个文件最大字节数
            backup_count: 保留的备份文件数量
            when: 按时间轮转时的基准 ("midnight", "H", "D", "W0"- "W6")
            interval: 轮转间隔
            console: 是否输出到控制台
        """
        logger = self._logger
        if logger is None:
            return

        level_map = {
            "DEBUG": logging.DEBUG,
            "INFO": logging.INFO,
            "WARNING": logging.WARNING,
            "ERROR": logging.ERROR,
            "CRITICAL": logging.CRITICAL,
        }
        log_level = level_map.get(level.upper(), logging.INFO)

        formatter = logging.Formatter(
            fmt="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )

        # 清除现有handlers
        logger.handlers.clear()

        # 文件Handler
        if log_file or log_dir:
            self._setup_file_handler(
                logger=logger,
                formatter=formatter,
                log_file=log_file,
                log_dir=log_dir,
                rotation=rotation,
                max_bytes=max_bytes,
                backup_count=backup_count,
                when=when,
                interval=interval,
                level=log_level,
            )

        # 控制台Handler
        if console:
            console_handler = logging.StreamHandler()
            console_handler.setLevel(log_level)
            console_handler.setFormatter(formatter)
            logger.addHandler(console_handler)

        logger.setLevel(log_level)

    def _setup_file_handler(
        self,
        logger: logging.Logger,
        formatter: logging.Formatter,
        log_file: Optional[str],
        log_dir: Optional[str],
        rotation: str,
        max_bytes: int,
        backup_count: int,
        when: str,
        interval: int,
        level: int,
    ) -> None:
        """设置文件Handler"""
        if log_dir:
            log_path = Path(log_dir)
            log_path.mkdir(parents=True, exist_ok=True)
            file_path = (
                log_path / f"emr_tracker_{datetime.now().strftime('%Y%m%d')}.log"
            )
        elif log_file:
            file_path = Path(log_file)
            file_path.parent.mkdir(parents=True, exist_ok=True)
        else:
            return

        if rotation == "size":
            file_handler = RotatingFileHandler(
                filename=str(file_path),
                maxBytes=max_bytes,
                backupCount=backup_count,
                encoding="utf-8",
            )
        else:
            file_handler = TimedRotatingFileHandler(
                filename=str(file_path),
                when=when,
                interval=interval,
                backupCount=backup_count,
                encoding="utf-8",
            )

        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    def get_logger(self) -> logging.Logger:
        """获取日志记录器"""
        return self._logger or logging.getLogger("emr_tracker")

    def debug(self, message: str, *args, **kwargs) -> None:
        """记录DEBUG级别日志"""
        self.get_logger().debug(message, *args, **kwargs)

    def info(self, message: str, *args, **kwargs) -> None:
        """记录INFO级别日志"""
        self.get_logger().info(message, *args, **kwargs)

    def warning(self, message: str, *args, **kwargs) -> None:
        """记录WARNING级别日志"""
        self.get_logger().warning(message, *args, **kwargs)

    def error(self, message: str, *args, **kwargs) -> None:
        """记录ERROR级别日志"""
        self.get_logger().error(message, *args, **kwargs)

    def critical(self, message: str, *args, **kwargs) -> None:
        """记录CRITICAL级别日志"""
        self.get_logger().critical(message, *args, **kwargs)


# 全局日志管理器实例
_logger_manager = LoggerManager()


def get_logger() -> logging.Logger:
    """获取全局日志记录器"""
    return _logger_manager.get_logger()


def setup_log(
    level: str = "INFO",
    log_file: Optional[str] = None,
    log_dir: Optional[str] = None,
    rotation: str = "size",
    max_bytes: int = 10 * 1024 * 1024,
    backup_count: int = 5,
    when: str = "midnight",
    interval: int = 1,
    console: bool = True,
) -> None:
    """
    配置全局日志

    Args:
        level: 日志级别 (DEBUG/INFO/WARNING/ERROR)
        log_file: 日志文件名
        log_dir: 日志目录
        rotation: 轮转方式 "size" 或 "time"
        max_bytes: 按大小轮转时单个文件最大字节数
        backup_count: 保留的备份文件数量
        when: 按时间轮转时的基准
        interval: 轮转间隔
        console: 是否输出到控制台
    """
    _logger_manager.setup(
        level=level,
        log_file=log_file,
        log_dir=log_dir,
        rotation=rotation,
        max_bytes=max_bytes,
        backup_count=backup_count,
        when=when,
        interval=interval,
        console=console,
    )


def log_exception(exc: Exception, context: Optional[str] = None) -> None:
    """
    记录异常信息

    Args:
        exc: 异常对象
        context: 上下文信息
    """
    logger = get_logger()
    exc_type = type(exc).__name__

    if context:
        logger.error(f"{context} - {exc_type}: {exc}")
    else:
        logger.error(f"{exc_type}: {exc}")

    logger.debug(f"异常堆栈: {traceback.format_exc()}")


def error_handler(
    func: Optional[Callable] = None, *, reraise: bool = False
) -> Callable:
    """
    全局错误处理装饰器

    Args:
        func: 被装饰的函数
        reraise: 是否重新抛出异常

    Returns:
        装饰后的函数

    Example:
        @error_handler
        def my_function():
            pass

        @error_handler(reraise=True)
        def my_function2():
            pass
    """

    def decorator(f: Callable) -> Callable:
        @wraps(f)
        def wrapper(*args, **kwargs):
            logger = get_logger()
            func_name = f.__name__

            try:
                return f(*args, **kwargs)
            except EMRTrackerError as e:
                logger.error(f"[{e.code}] {e.message} (函数: {func_name})")
                logger.debug(f"异常堆栈: {traceback.format_exc()}")
                if reraise:
                    raise
                return None
            except Exception as e:
                logger.error(f"执行 {func_name} 时发生错误: {e}")
                logger.debug(f"异常堆栈: {traceback.format_exc()}")
                if reraise:
                    raise
                return None

        return wrapper

    if func is None:
        return decorator
    return decorator(func)


# 便捷函数
def debug(message: str, *args, **kwargs) -> None:
    """记录DEBUG日志"""
    get_logger().debug(message, *args, **kwargs)


def info(message: str, *args, **kwargs) -> None:
    """记录INFO日志"""
    get_logger().info(message, *args, **kwargs)


def warning(message: str, *args, **kwargs) -> None:
    """记录WARNING日志"""
    get_logger().warning(message, *args, **kwargs)


def error(message: str, *args, **kwargs) -> None:
    """记录ERROR日志"""
    get_logger().error(message, *args, **kwargs)


def critical(message: str, *args, **kwargs) -> None:
    """记录CRITICAL日志"""
    get_logger().critical(message, *args, **kwargs)
