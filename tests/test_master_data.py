"""
主数据管理模块单元测试
"""

import pytest
import yaml
from pathlib import Path
import tempfile

from master_data import (
    MasterDataManager,
    MasterDataCache,
    Department,
    Doctor,
    DepartmentNotFoundError,
    DoctorNotFoundError,
    MasterDataValidationError,
)


class TestDepartment:
    """科室数据模型测试"""

    def test_create_department(self):
        """测试创建科室"""
        dept = Department(dept_id="D001", dept_code="INT", dept_name="内科")
        assert dept.dept_id == "D001"
        assert dept.dept_code == "INT"
        assert dept.dept_name == "内科"
        assert dept.dept_type == "临床"
        assert dept.is_active is True

    def test_department_to_dict(self):
        """测试科室转字典"""
        dept = Department(
            dept_id="D001", dept_code="INT", dept_name="内科", dept_type="临床"
        )
        d = dept.to_dict()
        assert d["dept_id"] == "D001"
        assert d["dept_code"] == "INT"
        assert d["dept_name"] == "内科"
        assert d["dept_type"] == "临床"


class TestDoctor:
    """医生数据模型测试"""

    def test_create_doctor(self):
        """测试创建医生"""
        doctor = Doctor(
            doctor_id="DOCR001",
            doctor_code="E001",
            doctor_name="张伟",
            dept_id="D001",
            dept_name="内科",
            title="主任医师",
        )
        assert doctor.doctor_id == "DOCR001"
        assert doctor.doctor_name == "张伟"
        assert doctor.dept_id == "D001"
        assert doctor.title == "主任医师"
        assert doctor.is_qc_inspector is False

    def test_doctor_to_dict(self):
        """测试医生转字典"""
        doctor = Doctor(
            doctor_id="DOCR001",
            doctor_code="E001",
            doctor_name="张伟",
            dept_id="D001",
            dept_name="内科",
        )
        d = doctor.to_dict()
        assert d["doctor_id"] == "DOCR001"
        assert d["doctor_name"] == "张伟"


class TestMasterDataCache:
    """主数据缓存测试"""

    def test_singleton(self):
        """测试单例模式"""
        cache1 = MasterDataCache()
        cache2 = MasterDataCache()
        assert cache1 is cache2

    def test_add_department(self):
        """测试添加科室到缓存"""
        cache = MasterDataCache()
        cache.clear()
        dept = Department(dept_id="D001", dept_code="INT", dept_name="内科")
        cache.add_department(dept)

        assert cache.get_department("D001") == dept
        assert cache.get_department_by_name("内科") == dept

    def test_add_doctor(self):
        """测试添加医生到缓存"""
        cache = MasterDataCache()
        cache.clear()
        doctor = Doctor(
            doctor_id="DOCR001",
            doctor_code="E001",
            doctor_name="张伟",
            dept_id="D001",
            dept_name="内科",
        )
        cache.add_doctor(doctor)

        assert cache.get_doctor("DOCR001") == doctor
        assert cache.get_doctor_by_name("张伟") == doctor

    def test_get_doctors_by_department(self):
        """测试获取科室下的医生"""
        cache = MasterDataCache()
        cache.clear()
        dept = Department(dept_id="D001", dept_code="INT", dept_name="内科")
        cache.add_department(dept)

        doctor1 = Doctor(
            doctor_id="DOCR001",
            doctor_code="E001",
            doctor_name="张伟",
            dept_id="D001",
            dept_name="内科",
        )
        doctor2 = Doctor(
            doctor_id="DOCR002",
            doctor_code="E002",
            doctor_name="李娜",
            dept_id="D001",
            dept_name="内科",
        )
        cache.add_doctor(doctor1)
        cache.add_doctor(doctor2)

        doctors = cache.get_doctors_by_department("D001")
        assert len(doctors) == 2
        assert set(d.doctor_id for d in doctors) == {"DOCR001", "DOCR002"}

    def test_get_qc_inspectors(self):
        """测试获取质控师"""
        cache = MasterDataCache()
        cache.clear()

        doctor1 = Doctor(
            doctor_id="DOCR001",
            doctor_code="E001",
            doctor_name="张伟",
            dept_id="D001",
            dept_name="内科",
            is_qc_inspector=True,
        )
        doctor2 = Doctor(
            doctor_id="DOCR002",
            doctor_code="E002",
            doctor_name="李娜",
            dept_id="D001",
            dept_name="内科",
            is_qc_inspector=False,
        )
        cache.add_doctor(doctor1)
        cache.add_doctor(doctor2)

        qc_inspectors = cache.get_qc_inspectors()
        assert len(qc_inspectors) == 1
        assert qc_inspectors[0].doctor_name == "张伟"

    def test_get_statistics(self):
        """测试获取缓存统计"""
        cache = MasterDataCache()
        cache.clear()

        dept = Department(dept_id="D001", dept_code="INT", dept_name="内科")
        cache.add_department(dept)
        doctor = Doctor(
            doctor_id="DOCR001",
            doctor_code="E001",
            doctor_name="张伟",
            dept_id="D001",
            dept_name="内科",
        )
        cache.add_doctor(doctor)

        stats = cache.get_statistics()
        assert stats["department_count"] == 1
        assert stats["doctor_count"] == 1


class TestMasterDataManager:
    """主数据管理器测试"""

    @pytest.fixture
    def temp_dir(self):
        """创建临时目录"""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield Path(tmpdir)

    @pytest.fixture
    def valid_master_data_config(self, temp_dir):
        """创建有效主数据配置"""
        config_path = temp_dir / "master_data.yaml"
        config_data = {
            "departments": [
                {
                    "dept_id": "D001",
                    "dept_code": "INT",
                    "dept_name": "内科",
                    "dept_type": "临床",
                    "is_active": True,
                },
                {
                    "dept_id": "D002",
                    "dept_code": "SUR",
                    "dept_name": "外科",
                    "dept_type": "临床",
                    "is_active": True,
                },
                {
                    "dept_id": "D003",
                    "dept_code": "QC",
                    "dept_name": "质控科",
                    "dept_type": "行政",
                    "is_active": True,
                },
            ],
            "doctors": [
                {
                    "doctor_id": "DOCR001",
                    "doctor_code": "E001",
                    "doctor_name": "张伟",
                    "dept_id": "D001",
                    "dept_name": "内科",
                    "title": "主任医师",
                    "is_active": True,
                    "is_qc_inspector": False,
                },
                {
                    "doctor_id": "DOCR002",
                    "doctor_code": "E002",
                    "doctor_name": "李娜",
                    "dept_id": "D001",
                    "dept_name": "内科",
                    "title": "副主任医师",
                    "is_active": True,
                    "is_qc_inspector": False,
                },
                {
                    "doctor_id": "DOCR003",
                    "doctor_code": "E003",
                    "doctor_name": "王建国",
                    "dept_id": "D002",
                    "dept_name": "外科",
                    "title": "主任医师",
                    "is_active": True,
                    "is_qc_inspector": True,
                },
                {
                    "doctor_id": "DOCR004",
                    "doctor_code": "E004",
                    "doctor_name": "刘芳",
                    "dept_id": "D003",
                    "dept_name": "质控科",
                    "title": "主治医师",
                    "is_active": True,
                    "is_qc_inspector": True,
                },
            ],
        }
        with open(config_path, "w", encoding="utf-8") as f:
            yaml.dump(config_data, f)
        return str(config_path)

    def test_load_from_yaml(self, valid_master_data_config):
        """测试从YAML加载主数据"""
        manager = MasterDataManager()
        manager.load_from_yaml(valid_master_data_config)

        assert len(manager.get_all_departments()) == 3
        assert len(manager.get_all_doctors()) == 4

    def test_get_department(self, valid_master_data_config):
        """测试获取科室"""
        manager = MasterDataManager()
        manager.load_from_yaml(valid_master_data_config)

        dept = manager.get_department("D001")
        assert dept.dept_name == "内科"

    def test_get_department_not_found(self, valid_master_data_config):
        """测试获取不存在的科室"""
        manager = MasterDataManager()
        manager.load_from_yaml(valid_master_data_config)

        with pytest.raises(DepartmentNotFoundError):
            manager.get_department("D999")

    def test_get_doctor(self, valid_master_data_config):
        """测试获取医生"""
        manager = MasterDataManager()
        manager.load_from_yaml(valid_master_data_config)

        doctor = manager.get_doctor("DOCR001")
        assert doctor.doctor_name == "张伟"

    def test_get_doctor_not_found(self, valid_master_data_config):
        """测试获取不存在的医生"""
        manager = MasterDataManager()
        manager.load_from_yaml(valid_master_data_config)

        with pytest.raises(DoctorNotFoundError):
            manager.get_doctor("DOCR999")

    def test_get_doctor_by_name(self, valid_master_data_config):
        """测试根据姓名获取医生"""
        manager = MasterDataManager()
        manager.load_from_yaml(valid_master_data_config)

        doctor = manager.get_doctor_by_name("张伟")
        assert doctor is not None
        assert doctor.doctor_id == "DOCR001"

    def test_get_doctors_by_department(self, valid_master_data_config):
        """测试获取科室下的医生"""
        manager = MasterDataManager()
        manager.load_from_yaml(valid_master_data_config)

        doctors = manager.get_doctors_by_department("D001")
        assert len(doctors) == 2
        assert set(d.doctor_name for d in doctors) == {"张伟", "李娜"}

    def test_get_department_doctor_mapping(self, valid_master_data_config):
        """测试获取科室-医生映射"""
        manager = MasterDataManager()
        manager.load_from_yaml(valid_master_data_config)

        mapping = manager.get_department_doctor_mapping()
        assert "D001" in mapping
        assert "DOCR001" in mapping["D001"]
        assert "DOCR002" in mapping["D001"]

    def test_get_qc_inspectors(self, valid_master_data_config):
        """测试获取质控师"""
        manager = MasterDataManager()
        manager.load_from_yaml(valid_master_data_config)

        qc_inspectors = manager.get_qc_inspectors()
        assert len(qc_inspectors) == 2
        assert set(d.doctor_name for d in qc_inspectors) == {"王建国", "刘芳"}

    def test_add_department(self):
        """测试动态添加科室"""
        manager = MasterDataManager()
        dept = Department(dept_id="D100", dept_code="NEW", dept_name="新增科室")
        manager.add_department(dept)

        assert manager.get_department("D100").dept_name == "新增科室"

    def test_add_doctor(self):
        """测试动态添加医生"""
        manager = MasterDataManager()
        doctor = Doctor(
            doctor_id="DOCR100",
            doctor_code="E100",
            doctor_name="测试医生",
            dept_id="D001",
            dept_name="内科",
        )
        manager.add_doctor(doctor)

        assert manager.get_doctor("DOCR100").doctor_name == "测试医生"

    def test_export_to_dict(self, valid_master_data_config):
        """测试导出主数据"""
        manager = MasterDataManager()
        manager.load_from_yaml(valid_master_data_config)

        exported = manager.export_to_dict()
        assert "departments" in exported
        assert "doctors" in exported
        assert "metadata" in exported
        assert exported["metadata"]["department_count"] == 3
        assert exported["metadata"]["doctor_count"] == 4

    def test_get_active_departments(self, valid_master_data_config):
        """测试获取启用科室"""
        manager = MasterDataManager()
        manager.load_from_yaml(valid_master_data_config)

        active = manager.get_active_departments()
        assert len(active) == 3

    def test_get_active_doctors(self, valid_master_data_config):
        """测试获取启用医生"""
        manager = MasterDataManager()
        manager.load_from_yaml(valid_master_data_config)

        active = manager.get_active_doctors()
        assert len(active) == 4

    def test_load_invalid_file(self):
        """测试加载不存在的文件"""
        manager = MasterDataManager()
        with pytest.raises(MasterDataValidationError):
            manager.load_from_yaml("/nonexistent/path.yaml")

    def test_load_empty_config(self, temp_dir):
        """测试加载空配置"""
        config_path = temp_dir / "empty.yaml"
        with open(config_path, "w", encoding="utf-8") as f:
            yaml.dump({}, f)

        manager = MasterDataManager()
        with pytest.raises(MasterDataValidationError):
            manager.load_from_yaml(str(config_path))

    def test_get_cache_statistics(self, valid_master_data_config):
        """测试获取缓存统计"""
        manager = MasterDataManager()
        manager.load_from_yaml(valid_master_data_config)

        stats = manager.get_cache_statistics()
        assert stats["department_count"] == 3
        assert stats["doctor_count"] == 4
        assert stats["last_refresh"] is not None

    def test_clear_cache(self, valid_master_data_config):
        """测试清空缓存"""
        manager = MasterDataManager()
        manager.load_from_yaml(valid_master_data_config)

        assert len(manager.get_all_departments()) == 3
        manager.clear_cache()

        # 清空后数据仍在管理器中，但缓存被清空
        stats = manager.get_cache_statistics()
        assert stats["department_count"] == 0


class TestMasterDataEdgeCases:
    """主数据边界情况测试"""

    def test_department_with_parent(self):
        """测试带上级科室的科室"""
        dept = Department(
            dept_id="D001", dept_code="INT", dept_name="内科", parent_dept="D000"
        )
        assert dept.parent_dept == "D000"

    def test_inactive_department(self):
        """测试停用科室"""
        dept = Department(
            dept_id="D001", dept_code="INT", dept_name="内科", is_active=False
        )
        assert dept.is_active is False

    def test_doctor_with_specialty(self):
        """测试带专业方向的医生"""
        doctor = Doctor(
            doctor_id="DOCR001",
            doctor_code="E001",
            doctor_name="张伟",
            dept_id="D001",
            dept_name="内科",
            specialty="心血管",
        )
        assert doctor.specialty == "心血管"

    def test_doctor_qc_inspector(self):
        """测试质控师"""
        doctor = Doctor(
            doctor_id="DOCR001",
            doctor_code="E001",
            doctor_name="张伟",
            dept_id="D001",
            dept_name="内科",
            is_qc_inspector=True,
        )
        assert doctor.is_qc_inspector is True

    def test_empty_department_list(self):
        """测试空科室列表"""
        manager = MasterDataManager()
        manager._load_departments([])
        assert len(manager.get_all_departments()) == 0

    def test_empty_doctor_list(self):
        """测试空医生列表"""
        manager = MasterDataManager()
        manager._load_doctors([])
        assert len(manager.get_all_doctors()) == 0

    def test_get_nonexistent_department_by_name(self):
        """测试根据名称获取不存在的科室"""
        cache = MasterDataCache()
        cache.clear()
        result = cache.get_department_by_name("不存在的科室")
        assert result is None

    def test_get_nonexistent_doctor_by_name(self):
        """测试根据姓名获取不存在的医生"""
        cache = MasterDataCache()
        cache.clear()
        result = cache.get_doctor_by_name("不存在的医生")
        assert result is None
