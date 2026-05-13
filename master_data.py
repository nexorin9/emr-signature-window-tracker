"""
科室和医生主数据管理模块
支持从配置文件或数据库加载主数据，用于关联和分析
"""

from dataclasses import dataclass, field
from typing import Optional, Dict, List, Set
from datetime import datetime
from pathlib import Path
import yaml


class MasterDataError(Exception):
    """主数据相关错误基类"""

    pass


class DepartmentNotFoundError(MasterDataError):
    """科室未找到错误"""

    pass


class DoctorNotFoundError(MasterDataError):
    """医生未找到错误"""

    pass


class MasterDataValidationError(MasterDataError):
    """主数据验证错误"""

    pass


@dataclass
class Department:
    """
    科室主数据模型

    Attributes:
        dept_id: 科室ID
        dept_code: 科室代码
        dept_name: 科室名称
        dept_type: 科室类型（临床/医技/行政/后勤）
        parent_dept: 上级科室
        is_active: 是否启用
        created_at: 创建时间
        updated_at: 更新时间
    """

    dept_id: str
    dept_code: str
    dept_name: str
    dept_type: str = "临床"  # 临床/医技/行政/后勤
    parent_dept: Optional[str] = None
    is_active: bool = True
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "dept_id": self.dept_id,
            "dept_code": self.dept_code,
            "dept_name": self.dept_name,
            "dept_type": self.dept_type,
            "parent_dept": self.parent_dept,
            "is_active": self.is_active,
            "created_at": (
                self.created_at.isoformat()
                if isinstance(self.created_at, datetime)
                else self.created_at
            ),
            "updated_at": (
                self.updated_at.isoformat()
                if isinstance(self.updated_at, datetime)
                else self.updated_at
            ),
        }


@dataclass
class Doctor:
    """
    医生主数据模型

    Attributes:
        doctor_id: 医生ID
        doctor_code: 医生工号
        doctor_name: 医生姓名
        dept_id: 所属科室ID
        dept_name: 所属科室名称
        title: 职称（主任医师/副主任医师/主治医师/住院医师）
        specialty: 专业方向
        is_active: 是否启用
        is_qc_inspector: 是否为质控师
        created_at: 创建时间
        updated_at: 更新时间
    """

    doctor_id: str
    doctor_code: str
    doctor_name: str
    dept_id: str
    dept_name: str
    title: str = "住院医师"
    specialty: Optional[str] = None
    is_active: bool = True
    is_qc_inspector: bool = False
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "doctor_id": self.doctor_id,
            "doctor_code": self.doctor_code,
            "doctor_name": self.doctor_name,
            "dept_id": self.dept_id,
            "dept_name": self.dept_name,
            "title": self.title,
            "specialty": self.specialty,
            "is_active": self.is_active,
            "is_qc_inspector": self.is_qc_inspector,
            "created_at": (
                self.created_at.isoformat()
                if isinstance(self.created_at, datetime)
                else self.created_at
            ),
            "updated_at": (
                self.updated_at.isoformat()
                if isinstance(self.updated_at, datetime)
                else self.updated_at
            ),
        }


class MasterDataCache:
    """
    主数据缓存类
    提供内存缓存机制，加速主数据查询
    """

    _instance = None

    def __new__(cls):
        """单例模式"""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        self._department_cache: Dict[str, Department] = {}
        self._doctor_cache: Dict[str, Doctor] = {}
        self._dept_doctor_map: Dict[str, Set[str]] = {}  # dept_id -> set of doctor_ids
        self._doctor_name_index: Dict[str, str] = {}  # doctor_name -> doctor_id
        self._dept_name_index: Dict[str, str] = {}  # dept_name -> dept_id
        self._last_refresh: Optional[datetime] = None
        self._cache_enabled: bool = True

    def enable_cache(self) -> None:
        """启用缓存"""
        self._cache_enabled = True

    def disable_cache(self) -> None:
        """禁用缓存"""
        self._cache_enabled = True  # 仍然使用缓存，只是标记
        self.clear()

    def clear(self) -> None:
        """清空缓存"""
        self._department_cache.clear()
        self._doctor_cache.clear()
        self._dept_doctor_map.clear()
        self._doctor_name_index.clear()
        self._dept_name_index.clear()
        self._last_refresh = None

    def add_department(self, dept: Department) -> None:
        """添加科室到缓存"""
        self._department_cache[dept.dept_id] = dept
        self._dept_name_index[dept.dept_name] = dept.dept_id
        if dept.dept_id not in self._dept_doctor_map:
            self._dept_doctor_map[dept.dept_id] = set()

    def add_doctor(self, doctor: Doctor) -> None:
        """添加医生到缓存"""
        self._doctor_cache[doctor.doctor_id] = doctor
        self._doctor_name_index[doctor.doctor_name] = doctor.doctor_id
        if doctor.dept_id not in self._dept_doctor_map:
            self._dept_doctor_map[doctor.dept_id] = set()
        self._dept_doctor_map[doctor.dept_id].add(doctor.doctor_id)

    def get_department(self, dept_id: str) -> Optional[Department]:
        """获取科室"""
        return self._department_cache.get(dept_id)

    def get_department_by_name(self, dept_name: str) -> Optional[Department]:
        """根据名称获取科室"""
        dept_id = self._dept_name_index.get(dept_name)
        return self.get_department(dept_id) if dept_id else None

    def get_doctor(self, doctor_id: str) -> Optional[Doctor]:
        """获取医生"""
        return self._doctor_cache.get(doctor_id)

    def get_doctor_by_name(self, doctor_name: str) -> Optional[Doctor]:
        """根据姓名获取医生"""
        doctor_id = self._doctor_name_index.get(doctor_name)
        return self.get_doctor(doctor_id) if doctor_id else None

    def get_doctors_by_department(self, dept_id: str) -> List[Doctor]:
        """获取科室下的所有医生"""
        doctor_ids = self._dept_doctor_map.get(dept_id, set())
        return [
            self._doctor_cache[doc_id]
            for doc_id in doctor_ids
            if doc_id in self._doctor_cache
        ]

    def get_department_doctor_count(self, dept_id: str) -> int:
        """获取科室医生数量"""
        return len(self._dept_doctor_map.get(dept_id, set()))

    def get_all_departments(self) -> List[Department]:
        """获取所有科室"""
        return list(self._department_cache.values())

    def get_all_doctors(self) -> List[Doctor]:
        """获取所有医生"""
        return list(self._doctor_cache.values())

    def get_active_departments(self) -> List[Department]:
        """获取所有启用的科室"""
        return [d for d in self._department_cache.values() if d.is_active]

    def get_active_doctors(self) -> List[Doctor]:
        """获取所有启用的医生"""
        return [d for d in self._doctor_cache.values() if d.is_active]

    def get_qc_inspectors(self) -> List[Doctor]:
        """获取所有质控师"""
        return [
            d for d in self._doctor_cache.values() if d.is_active and d.is_qc_inspector
        ]

    def get_statistics(self) -> dict:
        """获取缓存统计信息"""
        return {
            "department_count": len(self._department_cache),
            "doctor_count": len(self._doctor_cache),
            "dept_doctor_map_size": len(self._dept_doctor_map),
            "last_refresh": (
                self._last_refresh.isoformat() if self._last_refresh else None
            ),
            "cache_enabled": self._cache_enabled,
        }


class MasterDataManager:
    """
    主数据管理器
    负责加载和管理科室、医生主数据
    """

    def __init__(self, config_path: Optional[str] = None):
        """
        初始化主数据管理器

        Args:
            config_path: 主数据配置文件路径（YAML格式）
        """
        self._cache = MasterDataCache()
        self._config_path = config_path
        self._departments: Dict[str, Department] = {}
        self._doctors: Dict[str, Doctor] = {}

    def load_from_yaml(self, file_path: str) -> None:
        """
        从YAML文件加载主数据

        Args:
            file_path: YAML文件路径
        """
        path = Path(file_path)
        if not path.exists():
            raise MasterDataValidationError(f"配置文件不存在: {file_path}")

        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)

        if not data:
            raise MasterDataValidationError("配置文件为空")

        # 加载科室数据
        if "departments" in data:
            self._load_departments(data["departments"])

        # 加载医生数据
        if "doctors" in data:
            self._load_doctors(data["doctors"])

        # 刷新缓存
        self._refresh_cache()
        self._cache._last_refresh = datetime.now()

    def _load_departments(self, dept_list: List[dict]) -> None:
        """加载科室数据"""
        for dept_data in dept_list:
            try:
                dept = Department(
                    dept_id=dept_data["dept_id"],
                    dept_code=dept_data.get("dept_code", dept_data["dept_id"]),
                    dept_name=dept_data["dept_name"],
                    dept_type=dept_data.get("dept_type", "临床"),
                    parent_dept=dept_data.get("parent_dept"),
                    is_active=dept_data.get("is_active", True),
                )
                self._departments[dept.dept_id] = dept
            except KeyError as e:
                raise MasterDataValidationError(f"科室数据缺少必要字段: {e}")

    def _load_doctors(self, doctor_list: List[dict]) -> None:
        """加载医生数据"""
        for doc_data in doctor_list:
            try:
                doctor = Doctor(
                    doctor_id=doc_data["doctor_id"],
                    doctor_code=doc_data.get("doctor_code", doc_data["doctor_id"]),
                    doctor_name=doc_data["doctor_name"],
                    dept_id=doc_data["dept_id"],
                    dept_name=doc_data.get("dept_name", ""),
                    title=doc_data.get("title", "住院医师"),
                    specialty=doc_data.get("specialty"),
                    is_active=doc_data.get("is_active", True),
                    is_qc_inspector=doc_data.get("is_qc_inspector", False),
                )
                self._doctors[doctor.doctor_id] = doctor
            except KeyError as e:
                raise MasterDataValidationError(f"医生数据缺少必要字段: {e}")

    def _refresh_cache(self) -> None:
        """刷新缓存"""
        self._cache.clear()
        for dept in self._departments.values():
            self._cache.add_department(dept)
        for doctor in self._doctors.values():
            self._cache.add_doctor(doctor)

    def add_department(self, dept: Department) -> None:
        """添加科室"""
        self._departments[dept.dept_id] = dept
        self._cache.add_department(dept)

    def add_doctor(self, doctor: Doctor) -> None:
        """添加医生"""
        self._doctors[doctor.doctor_id] = doctor
        self._cache.add_doctor(doctor)

    def get_department(self, dept_id: str) -> Department:
        """
        获取科室

        Args:
            dept_id: 科室ID

        Returns:
            Department对象

        Raises:
            DepartmentNotFoundError: 科室不存在
        """
        if dept_id not in self._departments:
            raise DepartmentNotFoundError(f"科室不存在: {dept_id}")
        return self._departments[dept_id]

    def get_doctor(self, doctor_id: str) -> Doctor:
        """
        获取医生

        Args:
            doctor_id: 医生ID

        Returns:
            Doctor对象

        Raises:
            DoctorNotFoundError: 医生不存在
        """
        if doctor_id not in self._doctors:
            raise DoctorNotFoundError(f"医生不存在: {doctor_id}")
        return self._doctors[doctor_id]

    def get_doctor_by_name(self, doctor_name: str) -> Optional[Doctor]:
        """根据姓名获取医生"""
        return self._cache.get_doctor_by_name(doctor_name)

    def get_doctors_by_department(self, dept_id: str) -> List[Doctor]:
        """获取科室下的所有医生"""
        return self._cache.get_doctors_by_department(dept_id)

    def get_department_doctor_mapping(self) -> Dict[str, List[str]]:
        """
        获取科室-医生映射关系

        Returns:
            字典，key为科室ID，value为医生ID列表
        """
        result = {}
        for dept_id in self._departments:
            doctors = self.get_doctors_by_department(dept_id)
            result[dept_id] = [d.doctor_id for d in doctors]
        return result

    def get_all_departments(self) -> List[Department]:
        """获取所有科室"""
        return list(self._departments.values())

    def get_all_doctors(self) -> List[Doctor]:
        """获取所有医生"""
        return list(self._doctors.values())

    def get_active_departments(self) -> List[Department]:
        """获取所有启用的科室"""
        return [d for d in self._departments.values() if d.is_active]

    def get_active_doctors(self) -> List[Doctor]:
        """获取所有启用的医生"""
        return [d for d in self._doctors.values() if d.is_active]

    def get_qc_inspectors(self) -> List[Doctor]:
        """获取所有质控师"""
        return self._cache.get_qc_inspectors()

    def export_to_dict(self) -> dict:
        """导出主数据为字典"""
        return {
            "departments": [d.to_dict() for d in self._departments.values()],
            "doctors": [d.to_dict() for d in self._doctors.values()],
            "metadata": {
                "export_time": datetime.now().isoformat(),
                "department_count": len(self._departments),
                "doctor_count": len(self._doctors),
            },
        }

    def get_cache_statistics(self) -> dict:
        """获取缓存统计信息"""
        return self._cache.get_statistics()

    def clear_cache(self) -> None:
        """清空缓存"""
        self._cache.clear()
