"""
系统配置与规则定义
"""
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from enum import Enum

class Language(Enum):
    PYTHON = "python"
    C = "c"
    JAVA = "java"
    JAVASCRIPT = "javascript"
    GO = "go"

@dataclass
class DecompilationRule:
    """反编译/重构规则定义"""
    id: str
    name: str
    description: str
    pattern: str  # 正则或AST匹配模式
    replacement_template: str
    priority: int = 1
    is_active: bool = True
    context_required: bool = False

@dataclass
class ProjectConfig:
    """项目配置"""
    project_id: str
    source_path: str
    target_path: str
    language: Language = Language.PYTHON
    rules: List[DecompilationRule] = field(default_factory=list)
    max_concurrency: int = 4
    context_window_size: int = 4096
    ai_model: str = "gpt-4"
    
# 默认规则示例
DEFAULT_RULES = [
    DecompilationRule(
        id="R001",
        name="Variable Renaming",
        description="Rename obfuscated variables based on context",
        pattern=r"var_[a-z0-9]{4}",
        replacement_template="{{inferred_name}}",
        priority=2,
        context_required=True
    ),
    DecompilationRule(
        id="R002",
        name="Control Flow Simplification",
        description="Convert goto patterns to structured loops",
        pattern="goto_label_\\w+",
        replacement_template="while true: ... break",
        priority=1
    )
]

SYSTEM_PROMPT = """
你是一个高级逆向工程专家。你的任务是分析反编译代码，理解其逻辑，
并根据规则进行重构，使其可读性更强。
你必须遵循 ReAct (Reasoning + Acting) 模式：
1. Thought: 分析当前代码片段和上下文。
2. Action: 选择工具 (search, read, write, verify)。
3. Observation: 观察工具返回结果。
4. Repeat: 直到任务完成。

可用工具:
- search_symbol: 搜索函数/变量定义
- find_references: 查找引用位置
- read_file: 读取文件内容
- write_file: 写入修改后的代码
- list_files: 列出项目文件树
- get_context: 获取代码上下文
"""
