"""
Web UI 界面模块
使用 FastAPI + React 提供交互式界面
"""
from fastapi import FastAPI, WebSocket, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
import asyncio
import json

from config.settings import ProjectConfig, DecompilationRule, Language
from core.project_manager import ConfigManager
from core.decompiler import AIAssistedDecompiler, RefactoringTask


# ==================== API Models ====================

class ProjectCreateRequest(BaseModel):
    project_id: str
    source_path: str
    target_path: str
    language: str = "python"

class TaskCreateRequest(BaseModel):
    description: str
    target_files: List[str] = []
    target_symbols: List[str] = []
    priority: int = 1

class RuleCreateRequest(BaseModel):
    id: str
    name: str
    description: str
    pattern: str
    replacement_template: str
    priority: int = 1
    is_active: bool = True


# ==================== Application ====================

app = FastAPI(title="AI Decompiler", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 全局状态
config_manager = ConfigManager()
active_decompilers: Dict[str, AIAssistedDecompiler] = {}


# ==================== Project APIs ====================

@app.post("/projects")
async def create_project(request: ProjectCreateRequest):
    """创建新项目"""
    try:
        config = config_manager.create_project(
            request.project_id,
            request.source_path,
            request.target_path,
            Language(request.language)
        )
        return {"success": True, "project_id": request.project_id}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/projects")
async def list_projects():
    """列出所有项目"""
    projects = config_manager.list_projects()
    return {"projects": projects}

@app.get("/projects/{project_id}")
async def get_project(project_id: str):
    """获取项目详情"""
    config = config_manager.load_project(project_id)
    if not config:
        raise HTTPException(status_code=404, detail="Project not found")
    
    return {
        "project_id": config.project_id,
        "source_path": config.source_path,
        "target_path": config.target_path,
        "language": config.language.value,
        "rules_count": len(config.rules),
        "max_concurrency": config.max_concurrency
    }

@app.delete("/projects/{project_id}")
async def delete_project(project_id: str):
    """删除项目"""
    success = config_manager.delete_project(project_id)
    if not success:
        raise HTTPException(status_code=404, detail="Project not found")
    return {"success": True}


# ==================== Decompilation APIs ====================

@app.post("/projects/{project_id}/initialize")
async def initialize_decompiler(project_id: str):
    """初始化反编译器"""
    config = config_manager.load_project(project_id)
    if not config:
        raise HTTPException(status_code=404, detail="Project not found")
    
    decompiler = AIAssistedDecompiler(config)
    await decompiler.initialize()
    active_decompilers[project_id] = decompiler
    
    return {"success": True, "message": f"Initialized {project_id}"}

@app.get("/projects/{project_id}/structure")
async def get_project_structure(project_id: str):
    """获取项目文件树结构"""
    if project_id not in active_decompilers:
        raise HTTPException(status_code=400, detail="Project not initialized")
    
    decompiler = active_decompilers[project_id]
    structure = decompiler.get_project_structure()
    return structure

@app.get("/projects/{project_id}/symbols/{symbol_name}")
async def get_symbol_info(project_id: str, symbol_name: str):
    """获取符号信息"""
    if project_id not in active_decompilers:
        raise HTTPException(status_code=400, detail="Project not initialized")
    
    decompiler = active_decompilers[project_id]
    info = decompiler.get_symbol_info(symbol_name)
    return info


# ==================== Task APIs ====================

@app.post("/projects/{project_id}/tasks")
async def create_task(project_id: str, request: TaskCreateRequest):
    """创建重构任务"""
    if project_id not in active_decompilers:
        raise HTTPException(status_code=400, detail="Project not initialized")
    
    import uuid
    task = RefactoringTask(
        id=str(uuid.uuid4())[:8],
        description=request.description,
        target_files=request.target_files,
        target_symbols=request.target_symbols,
        priority=request.priority
    )
    
    decompiler = active_decompilers[project_id]
    decompiler.add_task(task)
    
    return {"success": True, "task_id": task.id}

@app.post("/projects/{project_id}/tasks/{task_id}/execute")
async def execute_task(project_id: str, task_id: str):
    """执行任务"""
    if project_id not in active_decompilers:
        raise HTTPException(status_code=400, detail="Project not initialized")
    
    decompiler = active_decompilers[project_id]
    result = decompiler.execute_task(task_id)
    
    return result

@app.get("/projects/{project_id}/tasks")
async def list_tasks(project_id: str):
    """列出所有任务"""
    if project_id not in active_decompilers:
        raise HTTPException(status_code=400, detail="Project not initialized")
    
    decompiler = active_decompilers[project_id]
    tasks = [
        {
            "id": t.id,
            "description": t.description,
            "status": t.status,
            "priority": t.priority
        }
        for t in decompiler.tasks.values()
    ]
    return {"tasks": tasks}


# ==================== Rules APIs ====================

@app.post("/projects/{project_id}/rules")
async def add_rule(project_id: str, request: RuleCreateRequest):
    """添加规则"""
    config = config_manager.load_project(project_id)
    if not config:
        raise HTTPException(status_code=404, detail="Project not found")
    
    rule = DecompilationRule(
        id=request.id,
        name=request.name,
        description=request.description,
        pattern=request.pattern,
        replacement_template=request.replacement_template,
        priority=request.priority,
        is_active=request.is_active
    )
    
    config_manager.add_rule(project_id, rule)
    return {"success": True}

@app.get("/projects/{project_id}/rules")
async def list_rules(project_id: str):
    """列出所有规则"""
    config = config_manager.load_project(project_id)
    if not config:
        raise HTTPException(status_code=404, detail="Project not found")
    
    rules = [
        {
            "id": r.id,
            "name": r.name,
            "description": r.description,
            "pattern": r.pattern,
            "priority": r.priority,
            "is_active": r.is_active
        }
        for r in config.rules
    ]
    return {"rules": rules}


# ==================== Diff & Changes APIs ====================

@app.get("/projects/{project_id}/changes")
async def list_changes(project_id: str):
    """列出变更集"""
    if project_id not in active_decompilers:
        raise HTTPException(status_code=400, detail="Project not initialized")
    
    decompiler = active_decompilers[project_id]
    changes = decompiler.change_manager.list_change_sets(project_id)
    
    return {
        "changes": [
            {
                "id": cs.id,
                "status": cs.status,
                "files_count": len(cs.files),
                "created_at": cs.created_at.isoformat()
            }
            for cs in changes
        ]
    }

@app.post("/projects/{project_id}/changes/{change_id}/apply")
async def apply_changes(project_id: str, change_id: str):
    """应用变更"""
    if project_id not in active_decompilers:
        raise HTTPException(status_code=400, detail="Project not initialized")
    
    decompiler = active_decompilers[project_id]
    success = decompiler.change_manager.apply_changes(change_id)
    
    return {"success": success}

@app.post("/projects/{project_id}/changes/{change_id}/revert")
async def revert_changes(project_id: str, change_id: str):
    """回滚变更"""
    if project_id not in active_decompilers:
        raise HTTPException(status_code=400, detail="Project not initialized")
    
    decompiler = active_decompilers[project_id]
    success = decompiler.change_manager.revert_changes(change_id)
    
    return {"success": success}


# ==================== Report APIs ====================

@app.get("/projects/{project_id}/report")
async def export_report(project_id: str):
    """导出报告"""
    if project_id not in active_decompilers:
        raise HTTPException(status_code=400, detail="Project not initialized")
    
    decompiler = active_decompilers[project_id]
    report = decompiler.export_report()
    
    return json.loads(report)


# ==================== WebSocket for Real-time Updates ====================

@app.websocket("/ws/{project_id}")
async def websocket_endpoint(websocket: WebSocket, project_id: str):
    """WebSocket 连接用于实时更新"""
    await websocket.accept()
    
    if project_id not in active_decompilers:
        await websocket.send_json({"error": "Project not initialized"})
        await websocket.close()
        return
    
    decompiler = active_decompilers[project_id]
    
    try:
        while True:
            # 等待客户端消息
            data = await websocket.receive_text()
            message = json.loads(data)
            
            action = message.get("action")
            
            if action == "get_status":
                await websocket.send_json({
                    "type": "status",
                    "data": {
                        "indexed_symbols": len(decompiler.indexer.symbols),
                        "active_tasks": len([t for t in decompiler.tasks.values() 
                                            if t.status == "running"])
                    }
                })
            
            elif action == "subscribe_changes":
                # 订阅变更通知
                await websocket.send_json({
                    "type": "subscribed",
                    "project_id": project_id
                })
    
    except Exception as e:
        await websocket.send_json({"error": str(e)})


# ==================== Main Entry Point ====================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
