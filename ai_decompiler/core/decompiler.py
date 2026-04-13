"""
AI 驱动的反编译与代码重构引擎
集成 LLM、上下文感知、自动修改与验证
"""
import asyncio
from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass, field
from pathlib import Path

from config.settings import (
    ProjectConfig, DecompilationRule, SYSTEM_PROMPT, Language
)
from core.file_tree import CodeIndexer, SymbolInfo, MultiProjectManager
from core.react_engine import ReActEngine, RuleMatcher, ActionType, create_default_tools
from core.diff_viewer import DiffViewer, ChangeManager, FileDiff


@dataclass
class RefactoringTask:
    """重构任务"""
    id: str
    description: str
    target_files: List[str] = field(default_factory=list)
    target_symbols: List[str] = field(default_factory=list)
    priority: int = 1
    status: str = "pending"  # pending, running, completed, failed
    result: Dict[str, Any] = field(default_factory=dict)


class AIAssistedDecompiler:
    """
    AI 辅助反编译器
    
    核心功能:
    1. 项目分析与索引
    2. 上下文感知的代码理解
    3. ReAct 循环执行重构任务
    4. 规则匹配与自动修改
    5. 差异对比与变更管理
    6. 多项目并发处理
    """
    
    def __init__(self, config: ProjectConfig):
        self.config = config
        self.indexer = CodeIndexer(config.source_path)
        self.multi_project_mgr = MultiProjectManager()
        self.diff_viewer = DiffViewer()
        self.change_manager = ChangeManager()
        self.rule_matcher = RuleMatcher()
        
        # 初始化工具集
        self.tools = create_default_tools(self.indexer, self.change_manager)
        self.react_engine = ReActEngine(self.tools)
        
        self.tasks: Dict[str, RefactoringTask] = {}
        self.current_change_set = None
    
    async def initialize(self):
        """初始化：构建索引"""
        print(f"Initializing project: {self.config.project_id}")
        self.indexer.build_file_tree()
        await self.indexer.index_project_async(
            max_workers=self.config.max_concurrency
        )
        print(f"Indexed {len(self.indexer.symbols)} symbols")
    
    def add_task(self, task: RefactoringTask):
        """添加重构任务"""
        self.tasks[task.id] = task
    
    def execute_task(self, task_id: str) -> Dict[str, Any]:
        """执行单个重构任务"""
        if task_id not in self.tasks:
            return {'success': False, 'error': 'Task not found'}
        
        task = self.tasks[task_id]
        task.status = "running"
        
        # 创建变更集
        self.current_change_set = self.change_manager.create_change_set(
            self.config.project_id,
            description=task.description
        )
        
        # 准备上下文
        context = {
            'project_path': self.config.source_path,
            'target_files': task.target_files,
            'target_symbols': task.target_symbols,
            'rules': self.config.rules,
            'language': self.config.language.value
        }
        
        # 执行 ReAct 循环
        result = self.react_engine.execute(task.description, context)
        
        # 更新任务状态
        task.status = "completed" if result['success'] else "failed"
        task.result = result
        
        return result
    
    async def execute_all_tasks(self) -> Dict[str, Dict[str, Any]]:
        """并发执行所有任务"""
        results = {}
        
        # 简单并行执行（可以根据优先级优化）
        tasks = []
        for task_id, task in self.tasks.items():
            if task.status == "pending":
                tasks.append(self._execute_single_task(task_id))
        
        if tasks:
            task_results = await asyncio.gather(*tasks, return_exceptions=True)
            for task_id, result in zip(self.tasks.keys(), task_results):
                if isinstance(result, Exception):
                    results[task_id] = {'success': False, 'error': str(result)}
                else:
                    results[task_id] = result
        
        return results
    
    async def _execute_single_task(self, task_id: str) -> Dict[str, Any]:
        """执行单个任务的异步包装"""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None, 
            lambda: self.execute_task(task_id)
        )
    
    def search_and_refactor(self, symbol_name: str, new_name: str = None,
                           new_signature: str = None) -> FileDiff:
        """
        搜索符号并执行重构
        
        Args:
            symbol_name: 要重构的符号名
            new_name: 新名称（可选，由 AI 推断）
            new_signature: 新签名（可选）
        
        Returns:
            文件差异对象
        """
        # 查找符号定义
        symbols = self.indexer.search_symbol(symbol_name)
        if not symbols:
            return None
        
        # 查找所有引用
        references = self.indexer.find_references(symbol_name)
        
        # 获取上下文
        contexts = []
        for file_path, line_num, line_content in references[:10]:  # 限制数量
            context = self.indexer.get_context(file_path, line_num)
            contexts.append({
                'file': file_path,
                'line': line_num,
                'content': context
            })
        
        # 使用 AI 决定如何重构
        # TODO: 集成真实 LLM 调用
        ai_suggestion = self._generate_ai_suggestion(
            symbol_name, new_name, contexts
        )
        
        # 应用修改
        modified_files = []
        for ref in references:
            file_path = ref[0]
            old_content = self.indexer.file_contents.get(file_path, "")
            
            # 简单替换（实际应该用 AST 转换）
            new_content = old_content.replace(symbol_name, ai_suggestion.get('new_name', new_name))
            
            if old_content != new_content:
                self.change_manager.add_file_diff(
                    self.current_change_set.id if self.current_change_set else "temp",
                    file_path,
                    old_content,
                    new_content,
                    f"Rename {symbol_name} -> {ai_suggestion.get('new_name', new_name)}"
                )
                modified_files.append(file_path)
        
        return self.change_manager.diff_viewer.generate_diff(
            "", "", ", ".join(modified_files)
        )
    
    def _generate_ai_suggestion(self, symbol_name: str, 
                                user_hint: str,
                                contexts: List[Dict]) -> Dict[str, Any]:
        """
        生成 AI 建议
        
        在实际应用中，这里会调用 LLM API
        """
        # 模拟 AI 响应
        if user_hint:
            return {'new_name': user_hint}
        
        # 基于上下文推断名称
        # 这里是简化逻辑，实际应该分析语义
        inferred_name = f"renamed_{symbol_name}"
        
        return {'new_name': inferred_name}
    
    def apply_rules_to_file(self, file_path: str) -> tuple[str, List[Dict]]:
        """应用所有激活的规则到文件"""
        content = self.indexer.file_contents.get(file_path, "")
        if not content:
            try:
                with open(file_path, 'r') as f:
                    content = f.read()
            except:
                return content, []
        
        return self.rule_matcher.match_and_replace(content, self.config.rules)
    
    def verify_correctness(self, file_path: str) -> Dict[str, Any]:
        """验证修改后的代码正确性"""
        # 语法检查
        import ast
        try:
            with open(file_path, 'r') as f:
                content = f.read()
            ast.parse(content)
            syntax_valid = True
        except SyntaxError as e:
            return {
                'valid': False,
                'error_type': 'syntax',
                'message': str(e)
            }
        
        # TODO: 添加更多验证
        # - 类型检查
        # - 单元测试运行
        # - 静态分析
        
        return {
            'valid': True,
            'checks_passed': ['syntax'],
            'warnings': []
        }
    
    def get_project_structure(self) -> Dict[str, Any]:
        """获取项目结构"""
        def serialize_tree(node):
            return {
                'name': node.name,
                'path': node.path,
                'is_dir': node.is_dir,
                'size': node.size,
                'children': [serialize_tree(c) for c in node.children] if node.children else []
            }
        
        if not self.indexer.file_tree:
            self.indexer.build_file_tree()
        
        return serialize_tree(self.indexer.file_tree)
    
    def get_symbol_info(self, symbol_name: str) -> Dict[str, Any]:
        """获取符号详细信息"""
        symbols = self.indexer.search_symbol(symbol_name)
        if not symbols:
            return {'found': False}
        
        # 合并多个定义的信息
        references = self.indexer.find_references(symbol_name)
        
        return {
            'found': True,
            'definitions': [
                {
                    'file': s.file_path,
                    'line': s.line_start,
                    'type': s.type,
                    'signature': s.signature
                }
                for s in symbols
            ],
            'references_count': len(references),
            'reference_samples': references[:20]
        }
    
    def export_report(self) -> str:
        """导出反编译报告"""
        import json
        from datetime import datetime
        
        report = {
            'project_id': self.config.project_id,
            'generated_at': datetime.now().isoformat(),
            'statistics': {
                'total_symbols': len(self.indexer.symbols),
                'total_files': len(self.indexer.file_contents),
                'tasks_executed': len([t for t in self.tasks.values() 
                                      if t.status == 'completed']),
                'changes_applied': len(self.change_manager.list_change_sets())
            },
            'symbols_summary': {
                name: len(defs) for name, defs in self.indexer.symbols.items()
            },
            'change_sets': [
                {
                    'id': cs.id,
                    'status': cs.status,
                    'files_count': len(cs.files)
                }
                for cs in self.change_manager.list_change_sets()
            ]
        }
        
        return json.dumps(report, indent=2)


# 便捷函数
async def run_decompilation_project(source_path: str, target_path: str,
                                    rules: List[DecompilationRule] = None,
                                    language: Language = Language.PYTHON):
    """
    运行完整的反编译流程
    
    Args:
        source_path: 源代码路径
        target_path: 输出路径
        rules: 自定义规则列表
        language: 编程语言
    
    Returns:
        AIAssistedDecompiler 实例
    """
    import uuid
    
    config = ProjectConfig(
        project_id=str(uuid.uuid4())[:8],
        source_path=source_path,
        target_path=target_path,
        language=language,
        rules=rules or []
    )
    
    decompiler = AIAssistedDecompiler(config)
    await decompiler.initialize()
    
    return decompiler
