"""
项目配置管理模块
"""
import json
import os
from pathlib import Path
from typing import List, Optional
from config.settings import ProjectConfig, DecompilationRule, Language

class ConfigManager:
    """项目管理与配置持久化"""
    
    def __init__(self, config_dir: str = "projects"):
        self.config_dir = Path(config_dir)
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self.loaded_configs: dict[str, ProjectConfig] = {}
    
    def create_project(self, project_id: str, source_path: str, target_path: str, 
                      language: Language = Language.PYTHON) -> ProjectConfig:
        """创建新项目配置"""
        config = ProjectConfig(
            project_id=project_id,
            source_path=source_path,
            target_path=target_path,
            language=language
        )
        self.save_config(config)
        self.loaded_configs[project_id] = config
        return config
    
    def load_project(self, project_id: str) -> Optional[ProjectConfig]:
        """加载项目配置"""
        if project_id in self.loaded_configs:
            return self.loaded_configs[project_id]
        
        config_file = self.config_dir / f"{project_id}.json"
        if not config_file.exists():
            return None
        
        with open(config_file, 'r') as f:
            data = json.load(f)
        
        # 重建对象
        rules = [DecompilationRule(**r) for r in data.get('rules', [])]
        config = ProjectConfig(
            project_id=data['project_id'],
            source_path=data['source_path'],
            target_path=data['target_path'],
            language=Language(data.get('language', 'python')),
            rules=rules,
            max_concurrency=data.get('max_concurrency', 4),
            context_window_size=data.get('context_window_size', 4096),
            ai_model=data.get('ai_model', 'gpt-4')
        )
        self.loaded_configs[project_id] = config
        return config
    
    def save_config(self, config: ProjectConfig):
        """保存项目配置"""
        config_file = self.config_dir / f"{config.project_id}.json"
        data = {
            'project_id': config.project_id,
            'source_path': config.source_path,
            'target_path': config.target_path,
            'language': config.language.value,
            'rules': [
                {
                    'id': r.id,
                    'name': r.name,
                    'description': r.description,
                    'pattern': r.pattern,
                    'replacement_template': r.replacement_template,
                    'priority': r.priority,
                    'is_active': r.is_active,
                    'context_required': r.context_required
                }
                for r in config.rules
            ],
            'max_concurrency': config.max_concurrency,
            'context_window_size': config.context_window_size,
            'ai_model': config.ai_model
        }
        with open(config_file, 'w') as f:
            json.dump(data, f, indent=2)
    
    def add_rule(self, project_id: str, rule: DecompilationRule):
        """添加规则到项目"""
        config = self.load_project(project_id)
        if config:
            config.rules.append(rule)
            self.save_config(config)
    
    def list_projects(self) -> List[str]:
        """列出所有项目"""
        return [f.stem for f in self.config_dir.glob("*.json")]
    
    def delete_project(self, project_id: str) -> bool:
        """删除项目"""
        config_file = self.config_dir / f"{project_id}.json"
        if config_file.exists():
            config_file.unlink()
            self.loaded_configs.pop(project_id, None)
            return True
        return False
