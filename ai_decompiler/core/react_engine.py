"""
ReAct 循环执行引擎
实现 Reasoning + Acting 模式，支持工具调用和自动修改
"""
import re
import json
from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass, field
from enum import Enum

class ActionType(Enum):
    SEARCH_SYMBOL = "search_symbol"
    FIND_REFERENCES = "find_references"
    READ_FILE = "read_file"
    WRITE_FILE = "write_file"
    LIST_FILES = "list_files"
    GET_CONTEXT = "get_context"
    VERIFY_CODE = "verify_code"
    APPLY_RULE = "apply_rule"

@dataclass
class ToolResult:
    """工具执行结果"""
    success: bool
    data: Any
    error: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class ReActStep:
    """ReAct 循环单步"""
    thought: str
    action: ActionType
    action_input: Dict[str, Any]
    observation: Optional[ToolResult] = None

class ReActEngine:
    """
    ReAct (Reasoning + Acting) 执行引擎
    
    工作流程:
    1. 接收任务描述
    2. 进入循环:
       - Thought: 分析当前状态，决定下一步
       - Action: 选择并执行工具
       - Observation: 获取工具返回结果
    3. 直到任务完成或达到最大迭代次数
    """
    
    def __init__(self, tools: Dict[ActionType, Callable], max_iterations: int = 20):
        self.tools = tools
        self.max_iterations = max_iterations
        self.history: List[ReActStep] = []
        self.context: Dict[str, Any] = {}
    
    def reset(self):
        """重置引擎状态"""
        self.history = []
        self.context = {}
    
    def execute(self, task: str, initial_context: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        执行 ReAct 循环
        
        Args:
            task: 任务描述
            initial_context: 初始上下文（项目信息、文件内容等）
        
        Returns:
            执行结果
        """
        self.reset()
        if initial_context:
            self.context.update(initial_context)
        
        iteration = 0
        while iteration < self.max_iterations:
            # Step 1: Thought - 分析并决定行动
            thought, action, action_input = self._decide_action(task)
            
            if action is None:
                # 任务完成
                return {
                    'success': True,
                    'result': self.context.get('final_result', ''),
                    'history': self.history,
                    'iterations': iteration
                }
            
            step = ReActStep(
                thought=thought,
                action=action,
                action_input=action_input
            )
            
            # Step 2: Action - 执行工具
            result = self._execute_action(action, action_input)
            step.observation = result
            
            # Step 3: Observation - 记录结果并更新上下文
            self.history.append(step)
            self.context['last_observation'] = result
            
            if not result.success:
                # 工具执行失败，尝试恢复或终止
                if self._should_retry(step):
                    continue
                else:
                    return {
                        'success': False,
                        'error': f"Tool execution failed: {result.error}",
                        'history': self.history,
                        'iterations': iteration
                    }
            
            iteration += 1
        
        return {
            'success': False,
            'error': 'Max iterations reached',
            'history': self.history,
            'iterations': iteration
        }
    
    def _decide_action(self, task: str) -> tuple[str, Optional[ActionType], Dict[str, Any]]:
        """
        决策下一步行动
        
        在实际应用中，这里会调用 LLM 来分析任务和历史记录，
        决定下一步应该采取什么行动。
        
        这里使用改进的规则匹配和启发式方法。
        """
        # TODO: 集成 LLM 进行智能决策
        # 目前使用改进的规则匹配作为示例
        
        last_obs = self.context.get('last_observation')
        
        # 检查是否已经处理完所有目标文件
        processed_files = self.context.get('processed_files', [])
        target_files = self.context.get('target_files', [])
        
        # 第一步：如果指定了目标文件，先读取它们
        if not self.history:
            if target_files:
                next_file = target_files[0]
                self.context['next_file'] = next_file
                self.context['file_index'] = 0
                return (
                    f"开始处理：首先读取目标文件 {next_file}",
                    ActionType.READ_FILE,
                    {'file_path': next_file}
                )
            else:
                # 没有指定文件，先列出项目结构
                return (
                    "首先了解项目结构和文件列表",
                    ActionType.LIST_FILES,
                    {'path': self.context.get('project_path', '.')}
                )
        
        # 根据上一步结果决定下一步
        if last_obs and last_obs.data:
            # 刚读取完一个文件
            if self.context.get('current_action') == 'reading':
                content = last_obs.data
                current_file = self.context.get('next_file', '')
                
                # 检查是否有目标符号需要搜索
                target_symbols = self.context.get('target_symbols', [])
                if target_symbols:
                    symbol = target_symbols[0]
                    self.context['current_symbol'] = symbol
                    return (
                        f"在 {current_file} 中搜索符号 {symbol} 的定义和引用",
                        ActionType.SEARCH_SYMBOL,
                        {'name': symbol}
                    )
                
                # 没有更多符号，标记文件已处理
                if current_file not in processed_files:
                    processed_files.append(current_file)
                    self.context['processed_files'] = processed_files
                
                # 检查是否有更多文件要处理
                file_index = self.context.get('file_index', 0)
                if target_files and file_index + 1 < len(target_files):
                    next_idx = file_index + 1
                    self.context['file_index'] = next_idx
                    next_file = target_files[next_idx]
                    self.context['next_file'] = next_file
                    return (
                        f"继续处理下一个文件：{next_file}",
                        ActionType.READ_FILE,
                        {'file_path': next_file}
                    )
                
                # 所有文件处理完成
                self.context['final_result'] = f"已完成 {len(processed_files)} 个文件的分析"
                return ("任务已完成", None, {})
            
            # 刚完成符号搜索
            if self.context.get('current_action') == 'searching':
                symbol = self.context.get('current_symbol', '')
                symbols_found = last_obs.data
                
                if symbols_found:
                    # 找到符号，查找引用
                    return (
                        f"找到符号 {symbol}，现在查找所有引用位置",
                        ActionType.FIND_REFERENCES,
                        {'symbol_name': symbol}
                    )
                else:
                    # 没找到符号，尝试下一个
                    target_symbols = self.context.get('target_symbols', [])
                    current_idx = self.context.get('symbol_index', 0)
                    if current_idx + 1 < len(target_symbols):
                        next_symbol = target_symbols[current_idx + 1]
                        self.context['symbol_index'] = current_idx + 1
                        self.context['current_symbol'] = next_symbol
                        return (
                            f"符号 {symbol} 未找到，尝试搜索 {next_symbol}",
                            ActionType.SEARCH_SYMBOL,
                            {'name': next_symbol}
                        )
                    return ("符号搜索完成", None, {})
            
            # 刚完成引用查找
            if self.context.get('current_action') == 'finding_refs':
                references = last_obs.data
                symbol = self.context.get('current_symbol', '')
                
                if references:
                    # 获取第一个引用的上下文
                    first_ref = references[0] if references else None
                    if first_ref and len(first_ref) >= 1:
                        ref_file = first_ref[0]
                        ref_line = first_ref[1] if len(first_ref) > 1 else 1
                        return (
                            f"获取 {symbol} 在 {ref_file}:{ref_line} 的上下文",
                            ActionType.GET_CONTEXT,
                            {'file_path': ref_file, 'line_number': ref_line}
                        )
                
                # 继续处理下一个符号
                target_symbols = self.context.get('target_symbols', [])
                current_idx = self.context.get('symbol_index', 0)
                if current_idx + 1 < len(target_symbols):
                    next_symbol = target_symbols[current_idx + 1]
                    self.context['symbol_index'] = current_idx + 1
                    self.context['current_symbol'] = next_symbol
                    return (
                        f"继续搜索下一个符号：{next_symbol}",
                        ActionType.SEARCH_SYMBOL,
                        {'name': next_symbol}
                    )
                
                # 所有符号处理完成
                self.context['final_result'] = f"已完成符号分析和引用查找"
                return ("任务已完成", None, {})
            
            # 刚获取上下文
            if self.context.get('current_action') == 'getting_context':
                # 已经有足够信息，可以建议修改
                self.context['final_result'] = "已收集足够的上下文信息用于重构"
                return ("已收集足够信息，任务完成", None, {})
            
            # 刚列出文件
            if isinstance(last_obs.data, dict) and 'files' in last_obs.data:
                files = last_obs.data['files']
                target_files = self.context.get('target_files', [])
                
                if not target_files and files:
                    # 自动选择前几个 Python 文件
                    py_files = [f for f in files if f.endswith('.py')][:5]
                    self.context['target_files'] = py_files
                    if py_files:
                        self.context['next_file'] = py_files[0]
                        self.context['file_index'] = 0
                        return (
                            f"从文件列表中选择 {len(py_files)} 个 Python 文件，开始读取第一个",
                            ActionType.READ_FILE,
                            {'file_path': py_files[0]}
                        )
        
        # 默认：根据当前状态推断下一步
        if not self.context.get('current_action'):
            # 初始状态后，尝试读取文件
            if self.context.get('next_file'):
                self.context['current_action'] = 'reading'
                return (
                    f"读取文件：{self.context['next_file']}",
                    ActionType.READ_FILE,
                    {'file_path': self.context['next_file']}
                )
        
        # 任务完成
        return ("任务已完成", None, {})
    
    def _execute_action(self, action: ActionType, input_data: Dict[str, Any]) -> ToolResult:
        """执行具体工具"""
        if action not in self.tools:
            return ToolResult(
                success=False,
                data=None,
                error=f"Unknown action: {action}"
            )
        
        try:
            result = self.tools[action](**input_data)
            
            # 更新当前动作状态，用于下一步决策
            if action == ActionType.READ_FILE:
                self.context['current_action'] = 'reading'
            elif action == ActionType.SEARCH_SYMBOL:
                self.context['current_action'] = 'searching'
            elif action == ActionType.FIND_REFERENCES:
                self.context['current_action'] = 'finding_refs'
            elif action == ActionType.GET_CONTEXT:
                self.context['current_action'] = 'getting_context'
            elif action == ActionType.LIST_FILES:
                self.context['current_action'] = 'listing'
            
            return ToolResult(success=True, data=result)
        except Exception as e:
            return ToolResult(
                success=False,
                data=None,
                error=str(e)
            )
    
    def _should_retry(self, step: ReActStep) -> bool:
        """判断是否应该重试"""
        # 简单的重试逻辑：如果是文件读取错误，可以尝试其他文件
        if step.action == ActionType.READ_FILE:
            return True
        return False
    
    def get_summary(self) -> str:
        """获取执行历史摘要"""
        summary_lines = []
        for i, step in enumerate(self.history):
            summary_lines.append(f"Step {i+1}:")
            summary_lines.append(f"  Thought: {step.thought}")
            summary_lines.append(f"  Action: {step.action.value}")
            if step.observation:
                status = "✓" if step.observation.success else "✗"
                summary_lines.append(f"  Observation: {status}")
        return '\n'.join(summary_lines)


class RuleMatcher:
    """规则匹配与执行引擎"""
    
    def __init__(self):
        self.compiled_patterns: Dict[str, re.Pattern] = {}
    
    def compile_rules(self, rules):
        """预编译正则规则"""
        for rule in rules:
            if rule.is_active:
                try:
                    self.compiled_patterns[rule.id] = re.compile(rule.pattern)
                except re.error as e:
                    print(f"Invalid pattern for rule {rule.id}: {e}")
    
    def match_and_replace(self, content: str, rules) -> tuple[str, List[Dict[str, Any]]]:
        """
        匹配规则并执行替换
        
        Returns:
            (modified_content, list of changes made)
        """
        self.compile_rules(rules)
        changes = []
        modified_content = content
        
        # 按优先级排序
        sorted_rules = sorted(
            [r for r in rules if r.is_active],
            key=lambda x: x.priority,
            reverse=True
        )
        
        for rule in sorted_rules:
            if rule.id not in self.compiled_patterns:
                continue
            
            pattern = self.compiled_patterns[rule.id]
            matches = list(pattern.finditer(modified_content))
            
            if matches:
                # 执行替换
                new_content, num_subs = pattern.subn(
                    rule.replacement_template,
                    modified_content
                )
                
                if num_subs > 0:
                    changes.append({
                        'rule_id': rule.id,
                        'rule_name': rule.name,
                        'matches': num_subs,
                        'positions': [(m.start(), m.end()) for m in matches[:10]]  # 限制记录数量
                    })
                    modified_content = new_content
        
        return modified_content, changes


# 工具函数示例
def create_default_tools(indexer, file_manager) -> Dict[ActionType, Callable]:
    """创建默认工具集"""
    
    def search_symbol(name: str):
        return indexer.search_symbol(name)
    
    def find_references(symbol_name: str):
        return indexer.find_references(symbol_name)
    
    def read_file(file_path: str):
        with open(file_path, 'r') as f:
            return f.read()
    
    def write_file(file_path: str, content: str):
        with open(file_path, 'w') as f:
            f.write(content)
        return {'success': True, 'path': file_path}
    
    def list_files(path: str):
        import os
        files = []
        for root, dirs, filenames in os.walk(path):
            for f in filenames:
                if not f.startswith('.'):
                    files.append(os.path.join(root, f))
        return {'files': sorted(files)}
    
    def get_context(file_path: str, line_number: int, context_lines: int = 10):
        return indexer.get_context(file_path, line_number, context_lines)
    
    def verify_code(file_path: str) -> Dict[str, Any]:
        # 简单的语法检查
        import ast
        try:
            with open(file_path, 'r') as f:
                content = f.read()
            ast.parse(content)
            return {'valid': True}
        except SyntaxError as e:
            return {'valid': False, 'error': str(e)}
    
    def apply_rule(file_path: str, rule_id: str):
        # 应用特定规则到文件
        return {'applied': True, 'rule_id': rule_id}
    
    return {
        ActionType.SEARCH_SYMBOL: search_symbol,
        ActionType.FIND_REFERENCES: find_references,
        ActionType.READ_FILE: read_file,
        ActionType.WRITE_FILE: write_file,
        ActionType.LIST_FILES: list_files,
        ActionType.GET_CONTEXT: get_context,
        ActionType.VERIFY_CODE: verify_code,
        ActionType.APPLY_RULE: apply_rule
    }
