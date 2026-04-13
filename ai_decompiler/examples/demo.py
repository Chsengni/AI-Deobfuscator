"""
示例演示脚本
展示如何使用 AI 反编译器进行代码重构
"""
import asyncio
from pathlib import Path

# 添加项目根目录到路径
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from config.settings import (
    ProjectConfig, DecompilationRule, Language, DEFAULT_RULES
)
from core.decompiler import AIAssistedDecompiler, RefactoringTask


async def demo():
    """演示反编译器的基本功能"""
    
    # 1. 创建示例项目
    print("=" * 60)
    print("Step 1: 创建项目配置")
    print("=" * 60)
    
    config = ProjectConfig(
        project_id="demo_project",
        source_path="./sample_source",
        target_path="./sample_output",
        language=Language.PYTHON,
        rules=DEFAULT_RULES,
        max_concurrency=4
    )
    
    # 创建示例源代码目录和文件
    sample_dir = Path(config.source_path)
    sample_dir.mkdir(parents=True, exist_ok=True)
    
    # 创建一个混淆的 Python 文件作为示例
    obfuscated_code = '''
def func_a(x_1234, y_5678):
    var_abcd = x_1234 + y_5678
    var_efgh = var_abcd * 2
    return var_efgh

def func_b(data_xyzw):
    result = []
    for i in range(len(data_xyzw)):
        temp = data_xyzw[i] * 3
        result.append(temp)
    return result

class Class_QWERTY:
    def __init__(self, val_asdf):
        self.val_asdf = val_asdf
    
    def method_zxcv(self, param_uiop):
        return self.val_asdf + param_uiop
'''
    
    sample_file = sample_dir / "module_obfuscated.py"
    with open(sample_file, 'w') as f:
        f.write(obfuscated_code)
    
    print(f"Created sample file: {sample_file}")
    print("\nOriginal code:")
    print(obfuscated_code)
    
    # 2. 初始化反编译器
    print("\n" + "=" * 60)
    print("Step 2: 初始化反编译器并构建索引")
    print("=" * 60)
    
    decompiler = AIAssistedDecompiler(config)
    await decompiler.initialize()
    
    # 3. 查看项目结构
    print("\n" + "=" * 60)
    print("Step 3: 项目结构")
    print("=" * 60)
    
    structure = decompiler.get_project_structure()
    print(f"Root: {structure['name']}")
    for child in structure.get('children', []):
        print(f"  - {child['name']} ({'dir' if child['is_dir'] else 'file'})")
    
    # 4. 搜索符号
    print("\n" + "=" * 60)
    print("Step 4: 搜索符号")
    print("=" * 60)
    
    symbols_to_search = ['func_a', 'func_b', 'Class_QWERTY']
    for symbol in symbols_to_search:
        info = decompiler.get_symbol_info(symbol)
        if info['found']:
            print(f"\n✓ Found: {symbol}")
            for defn in info['definitions']:
                print(f"  Type: {defn['type']}")
                print(f"  File: {defn['file']}")
                print(f"  Line: {defn['line']}")
                if defn.get('signature'):
                    print(f"  Signature: {defn['signature']}")
            print(f"  References: {info['references_count']} locations")
    
    # 5. 创建重构任务
    print("\n" + "=" * 60)
    print("Step 5: 创建并执行重构任务")
    print("=" * 60)
    
    # 任务 1: 重命名混淆的变量
    task1 = RefactoringTask(
        id="task_rename_vars",
        description="Rename obfuscated variables to meaningful names based on context",
        target_files=[str(sample_file)],
        target_symbols=['x_1234', 'y_5678', 'var_abcd', 'var_efgh']
    )
    decompiler.add_task(task1)
    
    # 任务 2: 重命名函数和类
    task2 = RefactoringTask(
        id="task_rename_functions",
        description="Rename functions and classes to follow naming conventions",
        target_files=[str(sample_file)],
        target_symbols=['func_a', 'func_b', 'Class_QWERTY', 'method_zxcv']
    )
    decompiler.add_task(task2)
    
    # 执行任务
    print("\nExecuting tasks...")
    results = await decompiler.execute_all_tasks()
    
    for task_id, result in results.items():
        status = "✓ Success" if result.get('success') else "✗ Failed"
        print(f"\n{task_id}: {status}")
        if result.get('history'):
            print(f"  Iterations: {result.get('iterations', 0)}")
            print(f"  Steps executed: {len(result.get('history', []))}")
    
    # 6. 应用规则进行自动修改
    print("\n" + "=" * 60)
    print("Step 6: 应用规则进行代码转换")
    print("=" * 60)
    
    modified_content, changes = decompiler.apply_rules_to_file(str(sample_file))
    
    if changes:
        print(f"\nApplied {len(changes)} rule(s):")
        for change in changes:
            print(f"  - {change['rule_name']}: {change['matches']} matches")
        
        print("\nModified code:")
        print(modified_content)
    else:
        print("No rules matched or all rules inactive")
    
    # 7. 验证代码正确性
    print("\n" + "=" * 60)
    print("Step 7: 验证修改后的代码")
    print("=" * 60)
    
    # 写入修改后的代码
    output_file = Path(config.target_path) / "module_refactored.py"
    output_file.parent.mkdir(parents=True, exist_ok=True)
    with open(output_file, 'w') as f:
        f.write(modified_content if changes else obfuscated_code)
    
    verification = decompiler.verify_correctness(str(output_file))
    print(f"Syntax valid: {verification.get('valid', False)}")
    if verification.get('checks_passed'):
        print(f"Checks passed: {', '.join(verification['checks_passed'])}")
    if verification.get('warnings'):
        print(f"Warnings: {verification['warnings']}")
    
    # 8. 导出报告
    print("\n" + "=" * 60)
    print("Step 8: 生成报告")
    print("=" * 60)
    
    report = decompiler.export_report()
    print(report)
    
    print("\n" + "=" * 60)
    print("演示完成!")
    print("=" * 60)
    print(f"\n输出文件：{output_file}")
    print("变更集已保存，可以使用 apply_changes 或 revert_changes 进行管理")


if __name__ == "__main__":
    asyncio.run(demo())
