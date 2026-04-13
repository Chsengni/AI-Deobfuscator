"""
左右对比视图与差异管理模块
支持代码修改前后的对比、差异合并、自动提交
"""
import difflib
from typing import List, Tuple, Dict, Optional, Any
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

@dataclass
class DiffHunk:
    """差异块"""
    start_old: int  # 原文件起始行
    start_new: int  # 新文件起始行
    count_old: int  # 原文件行数
    count_new: int  # 新文件行数
    lines: List[str]  # 差异行（带前缀）
    
@dataclass
class FileDiff:
    """文件差异"""
    file_path: str
    old_content: str
    new_content: str
    hunks: List[DiffHunk] = field(default_factory=list)
    timestamp: datetime = field(default_factory=datetime.now)
    description: str = ""

@dataclass
class ChangeSet:
    """变更集合"""
    id: str
    project_id: str
    files: List[FileDiff] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)
    status: str = "pending"  # pending, applied, reverted
    metadata: Dict[str, Any] = field(default_factory=dict)
    description: str = ""


class DiffViewer:
    """差异查看器 - 生成左右对比视图"""
    
    def __init__(self):
        self.diff_cache: Dict[str, FileDiff] = {}
    
    def generate_diff(self, old_content: str, new_content: str, 
                     file_path: str = "", context_lines: int = 3) -> FileDiff:
        """生成文件差异"""
        old_lines = old_content.splitlines(keepends=True)
        new_lines = new_content.splitlines(keepends=True)
        
        diff = difflib.unified_diff(
            old_lines,
            new_lines,
            fromfile=f"a/{file_path}",
            tofile=f"b/{file_path}",
            n=context_lines
        )
        
        diff_lines = list(diff)
        hunks = self._parse_hunks(diff_lines)
        
        file_diff = FileDiff(
            file_path=file_path,
            old_content=old_content,
            new_content=new_content,
            hunks=hunks
        )
        
        self.diff_cache[file_path] = file_diff
        return file_diff
    
    def _parse_hunks(self, diff_lines: List[str]) -> List[DiffHunk]:
        """解析 unified diff 格式为结构化的 hunks"""
        hunks = []
        current_hunk_lines = []
        start_old = start_new = count_old = count_new = 0
        
        for line in diff_lines:
            if line.startswith('@@'):
                # 保存之前的 hunk
                if current_hunk_lines and start_old > 0:
                    hunks.append(DiffHunk(
                        start_old=start_old,
                        start_new=start_new,
                        count_old=count_old,
                        count_new=count_new,
                        lines=current_hunk_lines.copy()
                    ))
                    current_hunk_lines = []
                
                # 解析新的 hunk header
                # 格式：@@ -start,count +start,count @@
                parts = line.split(' ')
                for part in parts:
                    if part.startswith('-'):
                        coords = part[1:].split(',')
                        start_old = int(coords[0])
                        count_old = int(coords[1]) if len(coords) > 1 else 1
                    elif part.startswith('+'):
                        coords = part[1:].split(',')
                        start_new = int(coords[0])
                        count_new = int(coords[1]) if len(coords) > 1 else 1
                
                current_hunk_lines.append(line)
            elif line.startswith(' ') or line.startswith('+') or line.startswith('-'):
                current_hunk_lines.append(line)
        
        # 添加最后一个 hunk
        if current_hunk_lines:
            hunks.append(DiffHunk(
                start_old=start_old,
                start_new=start_new,
                count_old=count_old,
                count_new=count_new,
                lines=current_hunk_lines
            ))
        
        return hunks
    
    def generate_html_diff(self, file_diff: FileDiff) -> str:
        """生成 HTML 格式的左右对比视图"""
        old_lines = file_diff.old_content.splitlines()
        new_lines = file_diff.new_content.splitlines()
        
        html = [
            '<!DOCTYPE html>',
            '<html><head>',
            '<style>',
            '.diff-container { display: flex; }',
            '.diff-pane { flex: 1; padding: 10px; overflow-x: auto; }',
            '.line-num { color: #999; user-select: none; }',
            '.added { background-color: #e6ffec; }',
            '.removed { background-color: #ffebe9; }',
            '.unchanged { background-color: #f6f8fa; }',
            'pre { margin: 0; font-family: monospace; }',
            '</style>',
            '</head><body>',
            f'<h2>Diff: {file_diff.file_path}</h2>',
            '<div class="diff-container">'
        ]
        
        # 左侧：原文件
        html.append('<div class="diff-pane">')
        html.append('<h3>Original</h3>')
        html.append('<pre>')
        for i, line in enumerate(old_lines, 1):
            css_class = 'unchanged'
            # 检查是否在移除的 hunk 中
            for hunk in file_diff.hunks:
                if hunk.start_old <= i < hunk.start_old + hunk.count_old:
                    if any(l.startswith('-') for l in hunk.lines):
                        css_class = 'removed'
                        break
            html.append(f'<span class="line-num">{i:4d}</span> {line}\n')
        html.append('</pre></div>')
        
        # 右侧：新文件
        html.append('<div class="diff-pane">')
        html.append('<h3>Modified</h3>')
        html.append('<pre>')
        for i, line in enumerate(new_lines, 1):
            css_class = 'unchanged'
            for hunk in file_diff.hunks:
                if hunk.start_new <= i < hunk.start_new + hunk.count_new:
                    if any(l.startswith('+') for l in hunk.lines):
                        css_class = 'added'
                        break
            html.append(f'<span class="line-num">{i:4d}</span> {line}\n')
        html.append('</pre></div>')
        
        html.append('</div></body></html>')
        return '\n'.join(html)
    
    def get_side_by_side_view(self, file_diff: FileDiff, 
                              max_lines: int = 100) -> List[Tuple[str, str, str]]:
        """
        获取并排视图数据
        
        Returns:
            List of tuples: (line_num_old, content_old, line_num_new, content_new, change_type)
        """
        result = []
        matcher = difflib.SequenceMatcher(None, 
                                         file_diff.old_content.splitlines(),
                                         file_diff.new_content.splitlines())
        
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == 'equal':
                for k in range(i2 - i1):
                    line_old = file_diff.old_content.splitlines()[i1 + k]
                    line_new = file_diff.new_content.splitlines()[j1 + k]
                    result.append((
                        str(i1 + k + 1),
                        line_old,
                        str(j1 + k + 1),
                        line_new,
                        'unchanged'
                    ))
            elif tag == 'replace':
                for k in range(max(i2 - i1, j2 - j1)):
                    line_old = file_diff.old_content.splitlines()[i1 + k] if k < i2 - i1 else ''
                    line_new = file_diff.new_content.splitlines()[j1 + k] if k < j2 - j1 else ''
                    result.append((
                        str(i1 + k + 1) if k < i2 - i1 else '',
                        line_old,
                        str(j1 + k + 1) if k < j2 - j1 else '',
                        line_new,
                        'modified'
                    ))
            elif tag == 'delete':
                for k in range(i2 - i1):
                    result.append((
                        str(i1 + k + 1),
                        file_diff.old_content.splitlines()[i1 + k],
                        '',
                        '',
                        'deleted'
                    ))
            elif tag == 'insert':
                for k in range(j2 - j1):
                    result.append((
                        '',
                        '',
                        str(j1 + k + 1),
                        file_diff.new_content.splitlines()[j1 + k],
                        'added'
                    ))
            
            if len(result) >= max_lines:
                break
        
        return result


class ChangeManager:
    """变更管理器 - 跟踪和管理所有代码修改"""
    
    def __init__(self, storage_path: str = "changes"):
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)
        self.change_sets: Dict[str, ChangeSet] = {}
        self.diff_viewer = DiffViewer()
    
    def create_change_set(self, project_id: str, description: str = "") -> ChangeSet:
        """创建新的变更集"""
        import uuid
        change_set = ChangeSet(
            id=str(uuid.uuid4())[:8],
            project_id=project_id,
            description=description
        )
        self.change_sets[change_set.id] = change_set
        return change_set
    
    def add_file_diff(self, change_set_id: str, file_path: str, 
                     old_content: str, new_content: str,
                     description: str = ""):
        """添加文件差异到变更集"""
        if change_set_id not in self.change_sets:
            raise ValueError(f"Change set {change_set_id} not found")
        
        file_diff = self.diff_viewer.generate_diff(
            old_content, new_content, file_path
        )
        file_diff.description = description
        
        self.change_sets[change_set_id].files.append(file_diff)
    
    def apply_changes(self, change_set_id: str) -> bool:
        """应用变更集到文件系统"""
        if change_set_id not in self.change_sets:
            return False
        
        change_set = self.change_sets[change_set_id]
        
        for file_diff in change_set.files:
            try:
                path = Path(file_diff.file_path)
                path.parent.mkdir(parents=True, exist_ok=True)
                with open(path, 'w') as f:
                    f.write(file_diff.new_content)
            except Exception as e:
                print(f"Error applying changes to {file_diff.file_path}: {e}")
                return False
        
        change_set.status = "applied"
        self._save_change_set(change_set)
        return True
    
    def revert_changes(self, change_set_id: str) -> bool:
        """回滚变更集"""
        if change_set_id not in self.change_sets:
            return False
        
        change_set = self.change_sets[change_set_id]
        
        for file_diff in change_set.files:
            try:
                with open(file_diff.file_path, 'w') as f:
                    f.write(file_diff.old_content)
            except Exception as e:
                print(f"Error reverting {file_diff.file_path}: {e}")
                return False
        
        change_set.status = "reverted"
        self._save_change_set(change_set)
        return True
    
    def _save_change_set(self, change_set: ChangeSet):
        """持久化变更集"""
        import json
        from datetime import datetime
        
        data = {
            'id': change_set.id,
            'project_id': change_set.project_id,
            'created_at': change_set.created_at.isoformat(),
            'status': change_set.status,
            'description': change_set.description,
            'files': [
                {
                    'file_path': f.file_path,
                    'description': f.description,
                    'hunks_count': len(f.hunks)
                }
                for f in change_set.files
            ]
        }
        
        with open(self.storage_path / f"{change_set.id}.json", 'w') as f:
            json.dump(data, f, indent=2)
    
    def list_change_sets(self, project_id: str = None) -> List[ChangeSet]:
        """列出变更集"""
        if project_id:
            return [cs for cs in self.change_sets.values() 
                   if cs.project_id == project_id]
        return list(self.change_sets.values())
    
    def export_diff_patch(self, change_set_id: str) -> str:
        """导出为 patch 格式"""
        if change_set_id not in self.change_sets:
            return ""
        
        change_set = self.change_sets[change_set_id]
        patch_lines = []
        
        for file_diff in change_set.files:
            patch_lines.append(f"diff --git a/{file_diff.file_path} b/{file_diff.file_path}")
            patch_lines.append(f"--- a/{file_diff.file_path}")
            patch_lines.append(f"+++ b/{file_diff.file_path}")
            
            for hunk in file_diff.hunks:
                patch_lines.extend(hunk.lines)
            
            patch_lines.append("")
        
        return '\n'.join(patch_lines)
