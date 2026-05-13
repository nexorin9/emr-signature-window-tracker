"""
端到端集成测试
测试从日志解析到报告生成的完整流程
"""

import pytest
import json
import os
import tempfile

from cli import run_analyze, run_report, run_export


class TestIntegrationAnalyzeReport:
    """测试 analyze → report 完整流程"""

    def setup_method(self):
        """测试前准备"""
        self.temp_dir = tempfile.mkdtemp()
        self.sample_his_log = os.path.join(self.temp_dir, "test_his_log.csv")
        self.sample_emr_log = os.path.join(self.temp_dir, "test_emr_log.csv")
        self.analyze_output = os.path.join(self.temp_dir, "analyze_output.json")
        self.report_output = os.path.join(self.temp_dir, "report.html")
        self.export_output = os.path.join(self.temp_dir, "export.csv")

        # 创建测试用HIS日志
        with open(self.sample_his_log, "w", encoding="utf-8") as f:
            f.write("record_id,event_type,timestamp,operator,department,patient_id\n")
            f.write("R001,doctor_sign,2025-05-08 10:00:00,张医生,内科,P001\n")
            f.write("R001,qc_sign,2025-05-08 14:00:00,李质控,内科,P001\n")
            f.write("R002,doctor_sign,2025-05-08 09:00:00,王医生,外科,P002\n")
            f.write("R003,doctor_sign,2025-05-08 08:00:00,周医生,内科,P003\n")

        # 创建测试用EMR日志
        with open(self.sample_emr_log, "w", encoding="utf-8") as f:
            f.write("record_id,event_type,timestamp,operator,department,patient_id\n")
            f.write("R002,qc_sign,2025-05-08 12:00:00,李质控,外科,P002\n")
            f.write("R003,qc_sign,2025-05-08 10:00:00,陈质控,内科,P003\n")

    def teardown_method(self):
        """测试后清理"""
        import shutil

        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_analyze_command(self):
        """测试 analyze 命令"""
        result = run_analyze(
            input_files=[self.sample_his_log, self.sample_emr_log],
            config_path=None,
            output_path=self.analyze_output,
        )

        assert result == 0, "analyze command should succeed"
        assert os.path.exists(self.analyze_output), "analyze output should be created"

        # 验证输出内容
        with open(self.analyze_output, "r", encoding="utf-8") as f:
            data = json.load(f)

        assert "total_records" in data
        assert "pending_count" in data
        assert "records" in data
        assert data["total_records"] >= 3, "should have at least 3 records"

    def test_report_command(self):
        """测试 report 命令"""
        # 先运行分析生成数据
        run_analyze(
            input_files=[self.sample_his_log, self.sample_emr_log],
            config_path=None,
            output_path=self.analyze_output,
        )

        # 生成报告
        result = run_report(
            input_file=self.analyze_output, output_path=self.report_output
        )

        assert result == 0, "report command should succeed"
        assert os.path.exists(self.report_output), "report should be created"

        # 验证HTML内容
        with open(self.report_output, "r", encoding="utf-8") as f:
            content = f.read()

        assert "病历双签窗口期分析报告" in content
        assert "漏签风险清单" in content or "风险" in content

    def test_export_command(self):
        """测试 export 命令"""
        # 先运行分析生成数据
        run_analyze(
            input_files=[self.sample_his_log, self.sample_emr_log],
            config_path=None,
            output_path=self.analyze_output,
        )

        # 导出CSV
        result = run_export(
            input_file=self.analyze_output, output_path=self.export_output
        )

        assert result == 0, "export command should succeed"
        assert os.path.exists(self.export_output), "export file should be created"

        # 验证CSV内容
        with open(self.export_output, "r", encoding="utf-8-sig") as f:
            content = f.read()

        assert "病历号" in content or "record_id" in content.lower()


class TestIntegrationMultiSource:
    """测试多数据源关联功能"""

    def setup_method(self):
        """测试前准备"""
        self.temp_dir = tempfile.mkdtemp()
        self.his_log = os.path.join(self.temp_dir, "his.csv")
        self.emr_log = os.path.join(self.temp_dir, "emr.csv")
        self.output = os.path.join(self.temp_dir, "output.json")

    def teardown_method(self):
        """测试后清理"""
        import shutil

        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_same_record_multiple_logs(self):
        """测试同一病历在多个日志中有记录的情况"""
        # HIS日志
        with open(self.his_log, "w", encoding="utf-8") as f:
            f.write("record_id,event_type,timestamp,operator,department,patient_id\n")
            f.write("R100,doctor_sign,2025-05-08 10:00:00,张医生,内科,P100\n")

        # EMR日志（同一条病历的不同事件）
        with open(self.emr_log, "w", encoding="utf-8") as f:
            f.write("record_id,event_type,timestamp,operator,department,patient_id\n")
            f.write("R100,qc_sign,2025-05-08 15:00:00,李质控,内科,P100\n")
            f.write("R100,archive,2025-05-08 16:00:00,系统,内科,P100\n")

        result = run_analyze(
            input_files=[self.his_log, self.emr_log], output_path=self.output
        )

        assert result == 0
        with open(self.output, "r", encoding="utf-8") as f:
            data = json.load(f)

        # 验证去重和关联
        assert data["total_records"] == 1

    def test_parser_selection_by_filename(self):
        """测试根据文件名自动选择解析器"""
        # 创建 his_log.csv 和 emr_log.csv
        his_path = os.path.join(self.temp_dir, "his_log.csv")
        emr_path = os.path.join(self.temp_dir, "emr_log.csv")

        with open(his_path, "w", encoding="utf-8") as f:
            f.write("record_id,event_type,timestamp,operator,department,patient_id\n")
            f.write("R200,doctor_sign,2025-05-08 10:00:00,张医生,内科,P200\n")

        with open(emr_path, "w", encoding="utf-8") as f:
            f.write("record_id,event_type,timestamp,operator,department,patient_id\n")
            f.write("R200,qc_sign,2025-05-08 14:00:00,李质控,内科,P200\n")

        result = run_analyze(input_files=[his_path, emr_path], output_path=self.output)

        assert result == 0


class TestIntegrationFullWorkflow:
    """完整工作流集成测试"""

    def setup_method(self):
        """测试前准备"""
        self.temp_dir = tempfile.mkdtemp()

    def teardown_method(self):
        """测试后清理"""
        import shutil

        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_complete_workflow(self):
        """测试完整工作流：分析 → 报告 → 导出"""
        # 创建测试数据
        his_log = os.path.join(self.temp_dir, "his.csv")
        emr_log = os.path.join(self.temp_dir, "emr.csv")
        analyze_out = os.path.join(self.temp_dir, "analyze.json")
        report_out = os.path.join(self.temp_dir, "report.html")
        export_out = os.path.join(self.temp_dir, "export.csv")

        # HIS日志
        with open(his_log, "w", encoding="utf-8") as f:
            f.write("record_id,event_type,timestamp,operator,department,patient_id\n")
            f.write("R001,doctor_sign,2025-05-08 08:00:00,张医生,心内科,P001\n")
            f.write("R002,doctor_sign,2025-05-08 09:00:00,王医生,神经科,P002\n")
            f.write("R003,doctor_sign,2025-05-08 10:00:00,刘医生,内科,P003\n")

        # EMR日志
        with open(emr_log, "w", encoding="utf-8") as f:
            f.write("record_id,event_type,timestamp,operator,department,patient_id\n")
            f.write("R001,qc_sign,2025-05-08 12:00:00,陈质控,心内科,P001\n")
            f.write("R002,qc_sign,2025-05-08 11:00:00,陈质控,神经科,P002\n")
            f.write("R003,qc_sign,2025-05-08 13:00:00,陈质控,内科,P003\n")

        # Step 1: 分析
        result1 = run_analyze(input_files=[his_log, emr_log], output_path=analyze_out)
        assert result1 == 0, "analyze should succeed"
        assert os.path.exists(analyze_out), "analyze output should exist"

        # Step 2: 生成报告
        result2 = run_report(input_file=analyze_out, output_path=report_out)
        assert result2 == 0, "report should succeed"
        assert os.path.exists(report_out), "report should exist"

        # Step 3: 导出
        result3 = run_export(input_file=analyze_out, output_path=export_out)
        assert result3 == 0, "export should succeed"
        assert os.path.exists(export_out), "export should exist"

        # 验证最终数据
        with open(analyze_out, "r", encoding="utf-8") as f:
            data = json.load(f)

        assert data["total_records"] == 3
        assert data["qc_signed_count"] == 3
        assert data["doctor_signed_count"] == 3

    def test_workflow_with_pending_records(self):
        """测试有待签名记录的工作流"""
        his_log = os.path.join(self.temp_dir, "his.csv")
        emr_log = os.path.join(self.temp_dir, "emr.csv")
        analyze_out = os.path.join(self.temp_dir, "analyze.json")

        # HIS日志：R001 和 R002 医生已签，R003 医生未签
        with open(his_log, "w", encoding="utf-8") as f:
            f.write("record_id,event_type,timestamp,operator,department,patient_id\n")
            f.write("R001,doctor_sign,2025-05-08 08:00:00,张医生,内科,P001\n")
            f.write("R002,doctor_sign,2025-05-08 09:00:00,王医生,外科,P002\n")
            # R003 没有医生签名

        # EMR日志：只有 R001 的质控签名
        with open(emr_log, "w", encoding="utf-8") as f:
            f.write("record_id,event_type,timestamp,operator,department,patient_id\n")
            f.write("R001,qc_sign,2025-05-08 12:00:00,陈质控,内科,P001\n")
            # R002 没有质控签名

        result = run_analyze(input_files=[his_log, emr_log], output_path=analyze_out)

        assert result == 0
        with open(analyze_out, "r", encoding="utf-8") as f:
            data = json.load(f)

        # R001: doctor signed + qc signed (complete)
        # R002: doctor signed only, no qc (high risk / pending QC)
        # pending_count = 0 since both records have doctor_sign_time
        # high_risk should be 1 (R002 - doctor signed but no QC)
        assert data["pending_count"] == 0, "no fully pending records (both missing)"
        assert (
            data["high_risk_count"] >= 1
        ), "R002 should be high risk (doctor signed, qc pending)"


class TestIntegrationConfigChange:
    """测试配置变更流程"""

    def setup_method(self):
        """测试前准备"""
        self.temp_dir = tempfile.mkdtemp()
        self.his_log = os.path.join(self.temp_dir, "his.csv")
        self.config = os.path.join(self.temp_dir, "config.yaml")
        self.output = os.path.join(self.temp_dir, "output.json")

        # 创建测试日志
        with open(self.his_log, "w", encoding="utf-8") as f:
            f.write("record_id,event_type,timestamp,operator,department,patient_id\n")
            f.write("R001,doctor_sign,2025-05-08 08:00:00,张医生,内科,P001\n")
            f.write("R001,qc_sign,2025-05-08 10:00:00,李质控,内科,P001\n")

        # 创建自定义配置
        with open(self.config, "w", encoding="utf-8") as f:
            f.write("""
rules:
  - rule_id: "R001"
    threshold_hours: 1
    risk_level: "HIGH"
    enabled: true
    department: "内科"
    doctor: null
    record_type: null
""")

    def teardown_method(self):
        """测试后清理"""
        import shutil

        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_analyze_with_custom_config(self):
        """测试使用自定义配置进行分析"""
        result = run_analyze(
            input_files=[self.his_log], config_path=self.config, output_path=self.output
        )

        assert result == 0
        with open(self.output, "r", encoding="utf-8") as f:
            data = json.load(f)

        assert "records" in data


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
