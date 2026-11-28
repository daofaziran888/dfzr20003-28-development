"""业务路由汇总：所有模块共用一套资源路由，由领域服务完成分派。"""
from __future__ import annotations

from app.routers import clip_loan, resource, cross_module

# 固定路径必须先于 /api/{module} 注册：/api/clips 不能被当成业务模块，
# /api/cross 也不能被当成 entry_id。
ROUTERS = [clip_loan, cross_module, resource]
