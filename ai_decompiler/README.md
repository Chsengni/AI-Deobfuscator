# AI Decompiler - AI 辅助反编译与代码重构系统

一个基于 AI 的智能反编译和代码重构工具，支持项目管理、文件树浏览、左右对比、规则定义、ReAct 循环执行等功能。

## 功能特性

### 核心功能
- **项目管理**: 创建、加载、保存多个反编译项目配置
- **文件树浏览**: 可视化项目结构，支持多语言源代码
- **左右对比**: 代码修改前后的差异对比，生成 HTML/Unified Diff
- **规则定义**: 自定义正则匹配规则进行代码转换
- **设置管理**: 配置并发数、上下文窗口、AI 模型等参数

### AI 驱动
- **ReAct 循环引擎**: Reasoning + Acting 模式自动执行重构任务
- **上下文感知**: 理解代码语义，智能推断变量/函数含义
- **自动修改**: 基于规则或 AI 建议自动应用代码变更
- **工具集成**: search_symbol, find_references, read/write_file 等

### 高级特性
- **符号搜索**: 快速定位函数、变量、类的定义
- **引用查询**: 查找符号在项目中的所有使用位置
- **多项目并发**: 同时处理多个项目，异步索引和执行
- **正确性验证**: 语法检查、静态分析保证反编译质量
- **变更管理**: 变更集跟踪、应用/回滚、导出 patch

## 项目结构

```
ai_decompiler/
├── config/
│   └── settings.py          # 配置与规则定义
├── core/
│   ├── project_manager.py   # 项目管理
│   ├── file_tree.py         # 文件树与代码索引
│   ├── react_engine.py      # ReAct 执行引擎
│   ├── diff_viewer.py       # 差异对比
│   └── decompiler.py        # 主反编译器
├── ui/
│   └── api.py               # FastAPI Web 接口
├── examples/
│   └── demo.py              # 示例脚本
└── README.md
```

## 快速开始

### 安装依赖

```bash
pip install fastapi uvicorn pydantic
```

### 运行示例

```bash
cd ai_decompiler
python examples/demo.py
```

### 启动 Web API

```bash
python -m uvicorn ui.api:app --reload --host 0.0.0.0 --port 8000
```

访问 `http://localhost:8000/docs` 查看 API 文档。

## 使用示例

### 1. 创建项目并初始化

```python
from config.settings import ProjectConfig, Language
from core.decompiler import AIAssistedDecompiler

config = ProjectConfig(
    project_id="my_project",
    source_path="./source_code",
    target_path="./refactored",
    language=Language.PYTHON
)

decompiler = AIAssistedDecompiler(config)
await decompiler.initialize()
```

### 2. 搜索符号

```python
# 查找函数定义
info = decompiler.get_symbol_info("my_function")
print(info['definitions'])  # 位置、类型、签名

# 查找所有引用
refs = decompiler.indexer.find_references("my_variable")
```

### 3. 创建重构任务

```python
from core.decompiler import RefactoringTask

task = RefactoringTask(
    id="rename_vars",
    description="Rename obfuscated variables to meaningful names",
    target_files=["./source_code/module.py"],
    target_symbols=["var_1234", "func_abcd"]
)

decompiler.add_task(task)
result = decompiler.execute_task("rename_vars")
```

### 4. 应用规则

```python
from config.settings import DecompilationRule

rule = DecompilationRule(
    id="R001",
    name="Variable Renaming",
    pattern=r"var_[a-z0-9]{4}",
    replacement_template="{{inferred_name}}",
    priority=1
)

config.rules.append(rule)
modified_content, changes = decompiler.apply_rules_to_file("module.py")
```

### 5. 查看差异与应用变更

```python
# 获取变更集
changes = decompiler.change_manager.list_change_sets()

# 查看左右对比
for change in changes:
    for file_diff in change.files:
        html = decompiler.diff_viewer.generate_html_diff(file_diff)
        
# 应用或回滚
decompiler.change_manager.apply_changes(change_id)
# or
decompiler.change_manager.revert_changes(change_id)
```

## API 端点

| 方法 | 路径 | 描述 |
|------|------|------|
| POST | `/projects` | 创建项目 |
| GET | `/projects` | 列出项目 |
| POST | `/projects/{id}/initialize` | 初始化反编译器 |
| GET | `/projects/{id}/structure` | 获取文件树 |
| GET | `/projects/{id}/symbols/{name}` | 搜索符号 |
| POST | `/projects/{id}/tasks` | 创建任务 |
| POST | `/projects/{id}/tasks/{id}/execute` | 执行任务 |
| GET | `/projects/{id}/changes` | 列出变更 |
| POST | `/projects/{id}/changes/{id}/apply` | 应用变更 |

## 架构设计

```
┌─────────────────────────────────────────────────────┐
│                    Web UI / API                      │
└─────────────────────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────┐
│              AIAssistedDecompiler                    │
│  ┌──────────┐  ┌──────────┐  ┌──────────────────┐  │
│  │ Indexer  │  │ ReAct    │  │ Rule Matcher     │  │
│  │          │  │ Engine   │  │                  │  │
│  └──────────┘  └──────────┘  └──────────────────┘  │
│  ┌──────────┐  ┌──────────┐  ┌──────────────────┐  │
│  │ Diff     │  │ Change   │  │ Multi-Project    │  │
│  │ Viewer   │  │ Manager  │  │ Manager          │  │
│  └──────────┘  └──────────┘  └──────────────────┘  │
└─────────────────────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────┐
│              File System / Projects                  │
└─────────────────────────────────────────────────────┘
```

## 扩展与定制

### 添加新工具

```python
from core.react_engine import ActionType

def my_custom_tool(param1: str):
    # 实现工具逻辑
    return result

tools[ActionType.MY_CUSTOM] = my_custom_tool
```

### 集成 LLM

在 `react_engine.py` 的 `_decide_action` 方法中集成真实的 LLM 调用:

```python
def _decide_action(self, task: str):
    # 调用 OpenAI/Claude 等
    response = llm.chat(
        system=SYSTEM_PROMPT,
        messages=self.history
    )
    return parse_llm_response(response)
```

## License

MIT License
