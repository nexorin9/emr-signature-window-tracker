"""
数据备份和恢复模块
支持定期备份分析结果、配置和确认记录
"""

import json
import shutil
import zipfile
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any


@dataclass
class BackupMetadata:
    """备份元数据"""

    backup_id: str
    backup_time: datetime
    backup_type: str  # 'full', 'config', 'analysis', 'confirmation'
    description: str
    file_count: int
    total_size: int  # bytes
    source_version: str = "1.0"


@dataclass
class BackupInfo:
    """备份信息"""

    path: str
    metadata: BackupMetadata
    files: List[str]


class BackupError(Exception):
    """备份相关错误"""

    pass


class BackupManager:
    """
    数据备份管理器

    支持：
    - 全量备份（配置 + 分析结果 + 确认记录）
    - 分类备份（仅配置/仅分析结果/仅确认记录）
    - 备份恢复
    - 备份列表和清理
    """

    def __init__(
        self,
        backup_dir: str = "backups",
        config_path: str = "config.yaml",
        data_dir: str = "data",
        analysis_dir: str = "output",
    ):
        """
        初始化备份管理器

        Args:
            backup_dir: 备份存储目录
            config_path: 配置文件路径
            data_dir: 数据目录（包含确认记录等）
            analysis_dir: 分析结果输出目录
        """
        self.backup_dir = Path(backup_dir)
        self.config_path = Path(config_path)
        self.data_dir = Path(data_dir)
        self.analysis_dir = Path(analysis_dir)
        self._backup_sequence: int = 0

        # 确保备份目录存在
        self.backup_dir.mkdir(parents=True, exist_ok=True)

    def _generate_backup_id(self, backup_type: str) -> str:
        """生成备份ID"""
        self._backup_sequence += 1
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return f"{backup_type}_backup_{timestamp}_{self._backup_sequence:04d}"

    def _get_files_to_backup(
        self,
        include_config: bool = True,
        include_analysis: bool = True,
        include_confirmation: bool = True,
    ) -> Dict[str, List[Path]]:
        """
        获取需要备份的文件

        Returns:
            分类文件字典
        """
        files = {"config": [], "analysis": [], "confirmation": []}

        # 配置文件
        if include_config and self.config_path.exists():
            files["config"].append(self.config_path)

        # 分析结果目录
        if include_analysis and self.analysis_dir.exists():
            for pattern in ["*.csv", "*.json", "*.html"]:
                files["analysis"].extend(self.analysis_dir.glob(pattern))

        # 确认记录
        if include_confirmation:
            confirmation_file = self.data_dir / "confirmations.json"
            if confirmation_file.exists():
                files["confirmation"].append(confirmation_file)

        return files

    def create_backup(
        self,
        backup_type: str = "full",
        description: str = "",
        include_config: bool = True,
        include_analysis: bool = True,
        include_confirmation: bool = True,
    ) -> BackupInfo:
        """
        创建备份

        Args:
            backup_type: 备份类型 ('full', 'config', 'analysis', 'confirmation')
            description: 备份描述
            include_config: 是否包含配置
            include_analysis: 是否包含分析结果
            include_confirmation: 是否包含确认记录

        Returns:
            备份信息对象

        Raises:
            BackupError: 备份创建失败
        """
        # 根据类型确定包含内容
        if backup_type == "config":
            include_analysis = False
            include_confirmation = False
        elif backup_type == "analysis":
            include_config = False
            include_confirmation = False
        elif backup_type == "confirmation":
            include_config = False
            include_analysis = False

        files = self._get_files_to_backup(
            include_config=include_config,
            include_analysis=include_analysis,
            include_confirmation=include_confirmation,
        )

        total_files = sum(len(f) for f in files.values())
        if total_files == 0:
            raise BackupError("没有找到需要备份的文件")

        # 生成备份ID和路径
        backup_id = self._generate_backup_id(backup_type)
        backup_path = self.backup_dir / backup_id
        backup_path.mkdir(parents=True, exist_ok=True)

        # 复制文件到备份目录
        all_files = []
        total_size = 0

        for category, file_list in files.items():
            if not file_list:
                continue

            category_dir = backup_path / category
            category_dir.mkdir(parents=True, exist_ok=True)

            for src_file in file_list:
                dst_file = category_dir / src_file.name
                shutil.copy2(src_file, dst_file)
                total_size += dst_file.stat().st_size
                all_files.append(str(dst_file.relative_to(backup_path)))

        # 创建元数据文件
        metadata = BackupMetadata(
            backup_id=backup_id,
            backup_time=datetime.now(),
            backup_type=backup_type,
            description=description or f"{backup_type} backup",
            file_count=len(all_files),
            total_size=total_size,
        )

        metadata_file = backup_path / "metadata.json"
        with open(metadata_file, "w", encoding="utf-8") as f:
            metadata_dict = asdict(metadata)
            # 转换 datetime 为字符串
            metadata_dict["backup_time"] = metadata.backup_time.isoformat()
            json.dump(metadata_dict, f, ensure_ascii=False, indent=2)

        return BackupInfo(path=str(backup_path), metadata=metadata, files=all_files)

    def restore_backup(self, backup_path: str) -> Dict[str, int]:
        """
        从备份恢复

        Args:
            backup_path: 备份目录路径

        Returns:
            恢复结果统计 {'config': x, 'analysis': x, 'confirmation': x}

        Raises:
            BackupError: 备份恢复失败
        """
        backup_path = Path(backup_path)

        if not backup_path.exists():
            raise BackupError(f"备份目录不存在: {backup_path}")

        # 读取元数据
        metadata_file = backup_path / "metadata.json"
        if not metadata_file.exists():
            raise BackupError("备份元数据文件不存在")

        with open(metadata_file, "r", encoding="utf-8") as f:
            metadata_dict = json.load(f)

        restored_counts = {"config": 0, "analysis": 0, "confirmation": 0}

        # 恢复配置文件
        config_dir = backup_path / "config"
        if config_dir.exists():
            for file in config_dir.iterfiles() if hasattr(config_dir, 'iterfiles') else config_dir.iterdir():
                if file.is_file():
                    shutil.copy2(file, self.config_path)
                    restored_counts["config"] += 1

        # 恢复分析结果
        analysis_dir = backup_path / "analysis"
        if analysis_dir.exists():
            self.analysis_dir.mkdir(parents=True, exist_ok=True)
            for file in analysis_dir.iterfiles() if hasattr(analysis_dir, 'iterfiles') else analysis_dir.iterdir():
                if file.is_file():
                    shutil.copy2(file, self.analysis_dir / file.name)
                    restored_counts["analysis"] += 1

        # 恢复确认记录
        confirmation_file = backup_path / "confirmation" / "confirmations.json"
        if confirmation_file.exists():
            self.data_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(confirmation_file, self.data_dir / "confirmations.json")
            restored_counts["confirmation"] += 1

        return restored_counts

    def list_backups(self) -> List[BackupInfo]:
        """
        列出所有备份

        Returns:
            备份信息列表
        """
        backups = []

        for backup_path in sorted(
            self.backup_dir.iterdir(),
            key=lambda p: p.stat().st_mtime if p.is_dir() else 0,
            reverse=True,
        ):
            if not backup_path.is_dir():
                continue

            metadata_file = backup_path / "metadata.json"
            if not metadata_file.exists():
                continue

            try:
                with open(metadata_file, "r", encoding="utf-8") as f:
                    metadata_dict = json.load(f)

                # 转换备份时间
                if isinstance(metadata_dict.get("backup_time"), str):
                    metadata_dict["backup_time"] = datetime.fromisoformat(
                        metadata_dict["backup_time"]
                    )

                metadata = BackupMetadata(**metadata_dict)

                # 获取文件列表
                files = []
                for category in ["config", "analysis", "confirmation"]:
                    category_dir = backup_path / category
                    if category_dir.exists():
                        for f in category_dir.iterfiles() if hasattr(category_dir, 'iterfiles') else category_dir.iterdir():
                            if f.is_file():
                                files.append(str(f.relative_to(backup_path)))

                backups.append(
                    BackupInfo(
                        path=str(backup_path),
                        metadata=metadata,
                        files=files,
                    )
                )
            except (json.JSONDecodeError, KeyError, TypeError):
                continue

        return backups

    def delete_backup(self, backup_path: str) -> bool:
        """
        删除备份

        Args:
            backup_path: 备份目录路径

        Returns:
            是否成功删除
        """
        backup_path = Path(backup_path)

        if not backup_path.exists() or not backup_path.is_dir():
            return False

        try:
            shutil.rmtree(backup_path)
            return True
        except Exception:
            return False

    def cleanup_old_backups(self, max_backups: int = 10) -> int:
        """
        清理旧备份，保留最近的N个

        Args:
            max_backups: 最大保留备份数量

        Returns:
            删除的备份数量
        """
        backups = self.list_backups()

        if len(backups) <= max_backups:
            return 0

        deleted_count = 0
        # 按时间排序，最旧的在前
        sorted_backups = sorted(backups, key=lambda b: b.metadata.backup_time)

        for backup in sorted_backups[: len(backups) - max_backups]:
            if self.delete_backup(backup.path):
                deleted_count += 1

        return deleted_count

    def get_backup_stats(self) -> Dict[str, Any]:
        """
        获取备份统计信息

        Returns:
            统计信息字典
        """
        backups = self.list_backups()

        if not backups:
            return {
                "total_backups": 0,
                "total_size": 0,
                "by_type": {},
                "latest_backup": None,
            }

        total_size = sum(b.metadata.total_size for b in backups)
        by_type = {}

        for backup in backups:
            btype = backup.metadata.backup_type
            if btype not in by_type:
                by_type[btype] = {"count": 0, "size": 0}
            by_type[btype]["count"] += 1
            by_type[btype]["size"] += backup.metadata.total_size

        return {
            "total_backups": len(backups),
            "total_size": total_size,
            "by_type": by_type,
            "latest_backup": (
                backups[0].metadata.backup_time.isoformat()
                if backups else None
            ),
        }

    def export_backup_bundle(
        self, backup_path: str, output_path: Optional[str] = None
    ) -> str:
        """
        将备份导出为单个压缩文件

        Args:
            backup_path: 备份目录路径
            output_path: 输出文件路径，默认在备份目录同层

        Returns:
            压缩文件路径
        """
        backup_path = Path(backup_path)

        if not backup_path.exists():
            raise BackupError(f"备份目录不存在: {backup_path}")

        if output_path is None:
            output_path = str(backup_path) + ".zip"
        else:
            output_path = str(output_path)

        with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for file_path in backup_path.rglob("*"):
                if file_path.is_file():
                    arcname = file_path.relative_to(backup_path.parent)
                    zf.write(file_path, arcname)

        return output_path

    def import_backup_bundle(self, bundle_path: str) -> str:
        """
        从压缩文件导入备份

        Args:
            bundle_path: 压缩文件路径

        Returns:
            解压后的备份目录路径
        """
        bundle_path = Path(bundle_path)

        if not bundle_path.exists():
            raise BackupError(f"备份压缩文件不存在: {bundle_path}")

        # 生成目标目录名
        backup_id = bundle_path.stem
        dest_path = self.backup_dir / backup_id

        if dest_path.exists():
            raise BackupError(f"备份已存在: {dest_path}")

        # 解压
        with zipfile.ZipFile(bundle_path, "r") as zf:
            zf.extractall(self.backup_dir)

        return str(dest_path)