"""
日志模块单元测试
测试日志配置、轮转、异常类和错误处理装饰器
"""

import pytest
import logging
import tempfile
import os
from pathlib import Path

from logger import (
    LoggerManager,
    setup_log,
    get_logger,
    debug,
    info,
    warning,
    error,
    critical,
    log_exception,
    error_handler,
    EMRTrackerError,
    ParserError,
    DataValidationError,
    ConfigurationError,
    StateMachineError,
    ExportError,
    WindowAnalysisError,
)


class TestEMRTrackerError:
    """测试自定义异常类"""

    def test_base_exception(self):
        """测试基础异常"""
        exc = EMRTrackerError("测试错误")
        assert exc.message == "测试错误"
        assert exc.code is None
        assert str(exc) == "测试错误"

    def test_base_exception_with_code(self):
        """测试带代码的基础异常"""
        exc = EMRTrackerError("测试错误", code="TEST_CODE")
        assert exc.message == "测试错误"
        assert exc.code == "TEST_CODE"
        assert str(exc) == "[TEST_CODE] 测试错误"

    def test_parser_error(self):
        """测试解析错误"""
        exc = ParserError("解析失败", file_path="/path/to/file.csv", line=10)
        assert exc.code == "PARSER_ERROR"
        assert exc.file_path == "/path/to/file.csv"
        assert exc.line == 10
        assert "文件: /path/to/file.csv" in str(exc)
        assert "行号: 10" in str(exc)

    def test_data_validation_error(self):
        """测试数据验证错误"""
        exc = DataValidationError("验证失败", field="age", value=-1)
        assert exc.code == "VALIDATION_ERROR"
        assert exc.field == "age"
        assert exc.value == -1
        assert "字段: age" in str(exc)
        assert "值: -1" in str(exc)

    def test_configuration_error(self):
        """测试配置错误"""
        exc = ConfigurationError("配置项无效", config_key="threshold_hours")
        assert exc.code == "CONFIG_ERROR"
        assert exc.config_key == "threshold_hours"
        assert "配置项: threshold_hours" in str(exc)

    def test_state_machine_error(self):
        """测试状态机错误"""
        exc = StateMachineError(
            "非法状态转换", current_state="PENDING", event="ARCHIVE"
        )
        assert exc.code == "STATE_MACHINE_ERROR"
        assert exc.current_state == "PENDING"
        assert exc.event == "ARCHIVE"
        assert "PENDING" in str(exc)
        assert "ARCHIVE" in str(exc)

    def test_export_error(self):
        """测试导出错误"""
        exc = ExportError("导出失败", file_path="/path/to/export.csv")
        assert exc.code == "EXPORT_ERROR"
        assert exc.file_path == "/path/to/export.csv"
        assert "文件: /path/to/export.csv" in str(exc)

    def test_window_analysis_error(self):
        """测试窗口分析错误"""
        exc = WindowAnalysisError("分析失败", record_id="REC001")
        assert exc.code == "ANALYSIS_ERROR"
        assert exc.record_id == "REC001"
        assert "病历号: REC001" in str(exc)


class TestLoggerManager:
    """测试日志管理器"""

    def test_singleton(self):
        """测试单例模式"""
        manager1 = LoggerManager()
        manager2 = LoggerManager()
        assert manager1 is manager2

    def test_get_logger(self):
        """测试获取日志记录器"""
        manager = LoggerManager()
        logger = manager.get_logger()
        assert isinstance(logger, logging.Logger)
        assert logger.name == "emr_tracker"

    def test_setup_with_console(self):
        """测试配置控制台日志"""
        manager = LoggerManager()
        manager.setup(level="DEBUG", console=True)

        logger = manager.get_logger()
        assert logger.level == logging.DEBUG
        # 检查是否有ConsoleHandler
        console_handlers = [
            h
            for h in logger.handlers
            if isinstance(h, logging.StreamHandler)
            and not isinstance(
                h,
                (
                    logging.FileHandler,
                    logging.handlers.RotatingFileHandler,
                    logging.handlers.TimedRotatingFileHandler,
                ),
            )
        ]
        assert len(console_handlers) > 0

    def test_setup_with_file_rotation_size(self):
        """测试按大小轮转的文件日志"""
        with tempfile.TemporaryDirectory() as tmpdir:
            log_file = os.path.join(tmpdir, "test.log")
            manager = LoggerManager()
            manager.setup(
                level="INFO",
                log_file=log_file,
                rotation="size",
                max_bytes=1024,
                backup_count=3,
            )

            logger = manager.get_logger()
            file_handlers = [
                h
                for h in logger.handlers
                if isinstance(h, logging.handlers.RotatingFileHandler)
            ]
            assert len(file_handlers) > 0

            handler = file_handlers[0]
            assert handler.maxBytes == 1024
            assert handler.backupCount == 3

            # Close handlers to release file locks on Windows
            for handler in logger.handlers[:]:
                handler.close()
                logger.removeHandler(handler)

    def test_setup_with_file_rotation_time(self):
        """测试按时间轮转的文件日志"""
        with tempfile.TemporaryDirectory() as tmpdir:
            log_file = os.path.join(tmpdir, "test.log")
            manager = LoggerManager()
            manager.setup(
                level="INFO",
                log_file=log_file,
                rotation="time",
                when="midnight",
                backup_count=7,
            )

            logger = manager.get_logger()
            file_handlers = [
                h
                for h in logger.handlers
                if isinstance(h, logging.handlers.TimedRotatingFileHandler)
            ]
            assert len(file_handlers) > 0

            handler = file_handlers[0]
            # TimedRotatingFileHandler stores 'when' in uppercase
            assert handler.when.upper() == "MIDNIGHT"
            assert handler.backupCount == 7

            # Close handlers to release file locks on Windows
            for handler in logger.handlers[:]:
                handler.close()
                logger.removeHandler(handler)

    def test_setup_with_log_dir(self):
        """测试使用日志目录"""
        with tempfile.TemporaryDirectory() as tmpdir:
            log_dir = os.path.join(tmpdir, "logs")
            manager = LoggerManager()
            manager.setup(level="INFO", log_dir=log_dir, console=False)

            logger = manager.get_logger()
            file_handlers = [
                h for h in logger.handlers if isinstance(h, logging.FileHandler)
            ]
            assert len(file_handlers) > 0

            # Close handlers to release file locks on Windows
            for handler in logger.handlers[:]:
                handler.close()
                logger.removeHandler(handler)

    def test_log_levels(self):
        """测试各日志级别"""
        manager = LoggerManager()
        manager.setup(level="DEBUG", console=True)  # Reset and setup fresh
        logger = manager.get_logger()

        # 使用StringIO捕获日志输出
        import io

        stream = io.StringIO()
        string_handler = logging.StreamHandler(stream)
        string_handler.setLevel(logging.DEBUG)
        logger.addHandler(string_handler)

        manager.debug("debug message")
        manager.info("info message")
        manager.warning("warning message")
        manager.error("error message")
        manager.critical("critical message")

        output = stream.getvalue()
        assert "debug message" in output
        assert "info message" in output
        assert "warning message" in output
        assert "error message" in output
        assert "critical message" in output

        logger.removeHandler(string_handler)


class TestConvenienceFunctions:
    """测试便捷函数"""

    def test_setup_log(self):
        """测试setup_log函数"""
        setup_log(level="DEBUG", console=True)
        logger = get_logger()
        assert logger.level == logging.DEBUG

    def test_convenience_functions(self):
        """测试便捷日志函数"""
        import io

        # 重置logger
        manager = LoggerManager()
        manager.setup(level="DEBUG", console=True)

        logger = get_logger()
        stream = io.StringIO()
        handler = logging.StreamHandler(stream)
        handler.setLevel(logging.DEBUG)
        logger.addHandler(handler)

        debug("debug test")
        info("info test")
        warning("warning test")
        error("error test")
        critical("critical test")

        output = stream.getvalue()
        assert "debug test" in output
        assert "info test" in output
        assert "warning test" in output
        assert "error test" in output
        assert "critical test" in output

        logger.removeHandler(handler)


class TestLogException:
    """测试异常日志记录"""

    def test_log_exception_with_context(self):
        """测试带上下文的异常日志"""
        import io

        manager = LoggerManager()
        manager.setup(level="DEBUG", console=True)

        logger = get_logger()
        stream = io.StringIO()
        string_handler = logging.StreamHandler(stream)
        string_handler.setLevel(logging.DEBUG)
        logger.addHandler(string_handler)

        try:
            raise ValueError("测试异常")
        except ValueError as e:
            log_exception(e, context="在处理数据时")

        output = stream.getvalue()
        assert "ValueError" in output
        assert "在处理数据时" in output
        assert "测试异常" in output

        logger.removeHandler(string_handler)

    def test_log_exception_without_context(self):
        """测试不带上下文的异常日志"""
        import io

        manager = LoggerManager()
        manager.setup(level="DEBUG", console=True)

        logger = get_logger()
        stream = io.StringIO()
        string_handler = logging.StreamHandler(stream)
        string_handler.setLevel(logging.DEBUG)
        logger.addHandler(string_handler)

        try:
            raise ParserError("解析失败", file_path="test.csv", line=5)
        except EMRTrackerError as e:
            log_exception(e)

        output = stream.getvalue()
        assert "ParserError" in output
        assert "PARSER_ERROR" in output

        logger.removeHandler(string_handler)


class TestErrorHandlerDecorator:
    """测试错误处理装饰器"""

    def test_error_handler_default(self):
        """测试默认错误处理（不重新抛出）"""

        @error_handler
        def func_that_fails():
            raise ValueError("test error")

        result = func_that_fails()
        assert result is None

    def test_error_handler_reraise(self):
        """测试重新抛出异常"""

        @error_handler(reraise=True)
        def func_that_fails():
            raise ValueError("test error")

        with pytest.raises(ValueError, match="test error"):
            func_that_fails()

    def test_error_handler_with_emr_error(self):
        """测试处理EMRTrackerError"""

        @error_handler
        def func_with_emr_error():
            raise ConfigurationError("配置无效", config_key="threshold")

        result = func_with_emr_error()
        assert result is None

    def test_error_handler_success(self):
        """测试正常执行的函数"""

        @error_handler
        def func_that_succeeds(x):
            return x * 2

        result = func_that_succeeds(5)
        assert result == 10

    def test_error_handler_with_args(self):
        """测试带参数的函数"""

        @error_handler
        def func_with_args(a, b, c=10):
            return a + b + c

        result = func_with_args(1, 2, c=3)
        assert result == 6

    def test_error_handler_preserves_func_name(self):
        """测试装饰器保留函数名"""

        @error_handler
        def my_function():
            pass

        assert my_function.__name__ == "my_function"


class TestIntegration:
    """集成测试"""

    def test_full_logging_workflow(self):
        """测试完整日志工作流"""

        with tempfile.TemporaryDirectory() as tmpdir:
            log_dir = os.path.join(tmpdir, "logs")

            # 配置日志
            setup_log(
                level="DEBUG",
                log_dir=log_dir,
                rotation="size",
                max_bytes=2048,
                backup_count=2,
                console=True,
            )

            logger = get_logger()

            # 写入各种级别的日志
            debug("调试信息")
            info("一般信息")
            warning("警告信息")
            error("错误信息")

            # 验证日志文件创建
            log_files = list(Path(log_dir).glob("emr_tracker_*.log"))
            assert len(log_files) > 0

            # 验证日志内容
            with open(log_files[0], "r", encoding="utf-8") as f:
                content = f.read()
                assert "调试信息" in content
                assert "一般信息" in content
                assert "警告信息" in content
                assert "错误信息" in content

            # Close all handlers to release file locks on Windows
            for handler in logger.handlers[:]:
                handler.close()
                logger.removeHandler(handler)

    def test_exception_handling_integration(self):
        """测试异常处理的集成"""
        import io

        manager = LoggerManager()
        manager.setup(level="DEBUG", console=True)

        stream = io.StringIO()
        string_handler = logging.StreamHandler(stream)
        string_handler.setLevel(logging.DEBUG)
        logger = get_logger()
        logger.addHandler(string_handler)

        @error_handler
        def process_data(data):
            if data < 0:
                raise DataValidationError("数据不能为负数", field="data", value=data)
            return {"result": data * 2}

        # 正常情况
        result = process_data(5)
        assert result == {"result": 10}

        # 异常情况
        result = process_data(-1)
        assert result is None

        output = stream.getvalue()
        assert "DataValidationError" in output
        assert "VALIDATION_ERROR" in output
        assert "数据不能为负数" in output

        logger.removeHandler(string_handler)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
