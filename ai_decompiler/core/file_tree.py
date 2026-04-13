"""
文件树管理与代码索引模块
支持多项目并发、符号搜索、引用查询
"""
import os
import ast
from pathlib import Path
from typing import Dict, List, Set, Tuple, Optional, Any
from dataclasses import dataclass, field
import asyncio
from concurrent.futures import ThreadPoolExecutor

@dataclass
class SymbolInfo:
    """符号信息（函数/变量/类）"""
    name: str
    type: str  # 'function', 'class', 'variable'
    file_path: str
    line_start: int
    line_end: int
    signature: str = ""
    docstring: str = ""
    references: List[Tuple[str, int]] = field(default_factory=list)  # (file, line)

@dataclass
class FileNode:
    """文件树节点"""
    name: str
    path: str
    is_dir: bool
    children: List['FileNode'] = field(default_factory=list)
    size: int = 0

class CodeIndexer:
    """代码索引器 - 构建项目符号表"""
    
    def __init__(self, project_path: str):
        self.project_path = Path(project_path)
        self.symbols: Dict[str, List[SymbolInfo]] = {}  # symbol_name -> [SymbolInfo]
        self.file_tree: Optional[FileNode] = None
        self.file_contents: Dict[str, str] = {}
        
    def build_file_tree(self) -> FileNode:
        """构建项目文件树"""
        def _build_node(path: Path) -> FileNode:
            node = FileNode(
                name=path.name,
                path=str(path),
                is_dir=path.is_dir()
            )
            if node.is_dir:
                try:
                    for child in sorted(path.iterdir()):
                        if not child.name.startswith('.'):
                            node.children.append(_build_node(child))
                except PermissionError:
                    pass
            else:
                try:
                    node.size = path.stat().st_size
                except:
                    node.size = 0
            return node
        
        self.file_tree = _build_node(self.project_path)
        return self.file_tree
    
    def get_file_list(self) -> List[str]:
        """获取所有源代码文件列表"""
        extensions = {'.py', '.c', '.cpp', '.java', '.js', '.go'}
        files = []
        for ext in extensions:
            files.extend(str(p) for p in self.project_path.rglob(f"*{ext}"))
        return files
    
    def index_file(self, file_path: str) -> List[SymbolInfo]:
        """索引单个文件的符号"""
        path = Path(file_path)
        if not path.exists():
            return []
        
        try:
            with open(path, 'r', encoding='utf-8') as f:
                content = f.read()
            self.file_contents[str(path)] = content
        except Exception as e:
            print(f"Error reading {file_path}: {e}")
            return []
        
        symbols = []
        if path.suffix == '.py':
            symbols = self._parse_python_file(content, str(path))
        
        # 更新全局符号表
        for sym in symbols:
            if sym.name not in self.symbols:
                self.symbols[sym.name] = []
            self.symbols[sym.name].append(sym)
        
        return symbols
    
    def _parse_python_file(self, content: str, file_path: str) -> List[SymbolInfo]:
        """解析Python文件提取符号"""
        symbols = []
        try:
            tree = ast.parse(content)
        except SyntaxError:
            return symbols
        
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                sym = SymbolInfo(
                    name=node.name,
                    type='function',
                    file_path=file_path,
                    line_start=node.lineno,
                    line_end=node.end_lineno or node.lineno,
                    signature=self._get_function_signature(node),
                    docstring=ast.get_docstring(node) or ""
                )
                symbols.append(sym)
            elif isinstance(node, ast.ClassDef):
                sym = SymbolInfo(
                    name=node.name,
                    type='class',
                    file_path=file_path,
                    line_start=node.lineno,
                    line_end=node.end_lineno or node.lineno,
                    docstring=ast.get_docstring(node) or ""
                )
                symbols.append(sym)
            elif isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        sym = SymbolInfo(
                            name=target.id,
                            type='variable',
                            file_path=file_path,
                            line_start=node.lineno,
                            line_end=node.lineno
                        )
                        symbols.append(sym)
        
        return symbols
    
    def _get_function_signature(self, node: ast.FunctionDef) -> str:
        """获取函数签名"""
        args = []
        for arg in node.args.args:
            args.append(arg.arg)
        return f"{node.name}({', '.join(args)})"
    
    async def index_project_async(self, max_workers: int = 4):
        """异步索引整个项目"""
        files = self.get_file_list()
        
        def _index_file(file_path: str):
            return self.index_file(file_path)
        
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            loop = asyncio.get_event_loop()
            tasks = [loop.run_in_executor(executor, _index_file, f) for f in files]
            await asyncio.gather(*tasks)
    
    def search_symbol(self, name: str) -> List[SymbolInfo]:
        """搜索符号定义"""
        return self.symbols.get(name, [])
    
    def find_references(self, symbol_name: str) -> List[Tuple[str, int, str]]:
        """查找符号的所有引用位置"""
        references = []
        for file_path, content in self.file_contents.items():
            lines = content.split('\n')
            for i, line in enumerate(lines, 1):
                if symbol_name in line:
                    # 简单匹配，可以优化为更精确的AST分析
                    references.append((file_path, i, line.strip()))
        return references
    
    def get_context(self, file_path: str, line_number: int, 
                   context_lines: int = 10) -> str:
        """获取指定行的上下文代码"""
        content = self.file_contents.get(file_path, "")
        if not content:
            try:
                with open(file_path, 'r') as f:
                    content = f.read()
            except:
                return ""
        
        lines = content.split('\n')
        start = max(0, line_number - context_lines // 2)
        end = min(len(lines), line_number + context_lines // 2)
        return '\n'.join(lines[start:end])

class MultiProjectManager:
    """多项目管理器 - 支持并发处理多个项目"""
    
    def __init__(self):
        self.indexers: Dict[str, CodeIndexer] = {}
        self.executor = ThreadPoolExecutor(max_workers=8)
    
    def add_project(self, project_id: str, path: str):
        """添加项目到管理器"""
        indexer = CodeIndexer(path)
        indexer.build_file_tree()
        self.indexers[project_id] = indexer
    
    def remove_project(self, project_id: str):
        """移除项目"""
        self.indexers.pop(project_id, None)
    
    async def index_all_projects(self):
        """并发索引所有项目"""
        tasks = []
        for project_id, indexer in self.indexers.items():
            task = asyncio.create_task(indexer.index_project_async())
            tasks.append(task)
        await asyncio.gather(*tasks)
    
    def global_search(self, symbol_name: str) -> Dict[str, List[SymbolInfo]]:
        """在所有项目中搜索符号"""
        results = {}
        for project_id, indexer in self.indexers.items():
            found = indexer.search_symbol(symbol_name)
            if found:
                results[project_id] = found
        return results
    
    def shutdown(self):
        """关闭资源"""
        self.executor.shutdown(wait=True)
