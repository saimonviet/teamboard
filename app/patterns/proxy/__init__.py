from app.patterns.proxy.access_checker import ProjectAccessChecker
from app.patterns.proxy.analytics_access_proxy import AssignmentAccessProxy, StatisticsAccessProxy
from app.patterns.proxy.permissions import ProjectPermission, has_permission
from app.patterns.proxy.project_access_proxy import ProjectAccessProxy
from app.patterns.proxy.task_access_proxy import TaskAccessProxy

__all__ = [
    "AssignmentAccessProxy",
    "StatisticsAccessProxy",
    "ProjectAccessChecker",
    "ProjectAccessProxy",
    "ProjectPermission",
    "TaskAccessProxy",
    "has_permission",
]
